# Board enclosure probe: report

aicad at /home/user/aicad-after (origin/master@34dc0a9). Project: `docs/superpowers/practice/kits-after-probe/project/`. About 75 tool calls; the shell clock read 688s from the first command to the last check (the time between my turns comes on top of that). Final state: `aicad build parts/enclosure.py` gives **ok, 20 checks passed, 6 info** (all six are unused-port or card-available notes). `aicad build --only thermal,growth,rf` gives **11 of 11 passed**.

## 1. What I built

**Files:** `parts/board.py` (the bought board), `parts/enclosure.py` (the assembly, `__main_part__ = Enclosure`), and `project.toml`. The project is fdm/PETG. It gives `[materials.fr4]` εr 4.4, an assumed TCεr of +70 ppm/K, α 14e-6/K and k 0.3 W/mK.

**Made (PETG, printed):**
- **Base**, 101 x 81 x 36.3mm, printed floor down:
  - 2.5mm walls (Shell).
  - Four 6mm standoffs with M3 heat-set inserts on the board's 72 x 52mm pattern. The pattern is offset 6.5mm towards +y.
  - Four corner bosses up to the rim, with M3 inserts for the lid.
  - Two #8 pan-head wall-screw holes in the floor.
  - A 12.4mm hole for an M12 cable gland in the -y wall. That wall faces down when the floor is screwed to a wall.
  - A pointed 11 x 15mm window in the +y wall for the heatsink's pad.
- **Lid**, a 3.2mm plate, printed plate down:
  - A 4mm lip 0.3mm inside the wall, notched round the bosses.
  - Four countersunk M3 (M3_FLAT) holes.
  - Four 3mm pillars with M2.5 inserts that hold the antenna 3mm under the lid.

**Bought:**
- **Sensor board**: 80 x 60 x 1.6mm FR-4 with a 3mm component envelope.
- **TO-220 regulator** (LM7805-class), upright at the board's +y edge. Its tab is flush with that edge.
- **Outside heatsink**: black-anodised aluminium, a 40 x 30 x 3mm plate with five 15mm fins, outside the +y wall. A 10 x 14mm pad passes through the window onto the regulator's back.
- **Patch antenna**: `rf.PatchArray`, 1 x 1, on a 54 x 54 x 1.6mm FR-4 board. Patch up, ground under it. I cut four M2.5 holes into the kit's board with a Tool pattern.
- **Fasteners and gland**: M3x8 flat-head screws for the lid, M3x8 screws for the board, and the M12 gland (a `PanelPart` of my own, with assumed figures).

**How it works:** the floor is screwed to the wall. In the model +z points out of the wall and -y points down. The antenna's boresight is the lid's normal (+z), horizontal and away from the wall. The cable enters from below through the gland. The regulator's heat goes out through the wall into the outside heatsink, whose fins stand vertical when mounted.

**What aicad checked (the check names):**

| What | Check | Result |
|---|---|---|
| Parts don't collide | `no_interference` (board/base, lid/base, lid/board, antenna/board, antenna/lid, sink/base, sink/board) | pass |
| Board stack | `stack(pcb, board)`: the board and parts span their level exactly | pass |
| Lid lip clearance | `gap()` lip to front wall and lip to left wall, 0.2 to 0.35mm | 0.3mm (also measured with `aicad measure distance(...)`) |
| Lid screws | `screw_fits(M3x8)` lid into its inserts | pass (an M3x10 bottoms out) |
| Board screws | `screw_fits(M3x8)` board into its inserts | pass (an M3x6 engages too little) |
| Board clearance | `check` the board 0.5mm or more from the inner walls | pass |
| Prints | `min_wall()` on base and lid; no fdm lints | pass, including the pointed window and the teardropped gland hole |
| Regulator temperature, sealed box, 40°C day, 3.3W of sun on the lid | `thermal.network(ambient=40, enclosure=thermal.enclosure(...))` with `thermal.source` 2.8W on the regulator; `thermal.temps_ok` regulator below 110°C | **62.9°C (53.2 to 79.6)** |
| Box temperature | `thermal.temps_ok` base and lid below 65°C (PETG's HDT is about 70°C) | base 53.0 (46.8 to 59.1), lid 56.9 (50.9 to 63.9) |
| Lip clearance warm | `growth.free(anchor=base)` + `growth.gap_hot_ok` (front and left), min 0.1mm | 0.292mm (0.254 to 0.323) and 0.290mm (0.242 to 0.329) |
| Antenna beam | `rf.pattern`, `rf.beam_ok` (coverage 60°, gain 5) | 6.03 to 6.12 dBi; half-power widths 170 to 175° along x and 82° along y; points at θ 0, i.e. +z out of the lid |
| Antenna resonance warm | `rf.patch(strain=True)` reading the network's temperature and growth's strain; `rf.detune_ok(within=40 MHz)` | f_res 2.4459 GHz (2.4453 to 2.4468), -3.2 to -4.7 MHz |

The patch is sized by the kit at 28.81 x 37.23mm. Cold, with no lid, it resonates at 2.4496 GHz.

**Vents: none, on purpose.** The regulator's heat now leaves through the outside heatsink, and the network puts the box below PETG's limit without vents. Vents on an outdoor box would also let rain in. A breathable membrane vent would still be wise for pressure; it is not modelled.

## 2. Geometry I got wrong first

1. **The clip-on heatsink overlapped the regulator's tab by 0.5mm.** I placed the heatsink plate's centre on the tab's face and forgot that a `Box` is centred in x and y. The build's `parts-overlap` warning found it, with the overlap's box.
2. **The heatsink sat 4mm past the board's edge.** I put the regulator too close to the +y edge. I found it in the first board render.
3. **The heatsink's fins came out 20mm deep instead of 13mm.** I gave `Box(t, depth, height)` `.on(plate.back)` in the order (x, y, z). On a back face, the box's z goes along the face's normal and its y goes up. `aicad measure ...heatsink.bbox` showed the wrong size. I fixed it from `aicad help frames`.
4. **I wrote the lid lip's left gap against the wrong face.** The lid is turned over about y, so its `lip.left` ends up on the +x side. The gap check failed: it measured 95.7mm, and the message named both nearest points. The skill warns about exactly this, and I still did it.
5. **The heatsink pad missed its window by 3mm in z.** I centred the wall window on the regulator's whole back (body plus tab, centre 20.9mm). The `back` port is only the body's face, so the joint put the pad's centre at 17.7mm. `no_interference(sink, base)` found it and named the overlap box.
6. **The antenna board came out smaller than the patch** (16 x 16mm under a 37 x 29mm patch). I took `margin=8mm` to mean the board edge past the patch's edge. It actually means past the patch's centre. I saw it in `aicad inspect` before I built anything.
7. **The antenna substrate stayed at 0.813mm.** I wrote `thickness = 1.6 * mm` without an annotation, and aicad ignored it silently. `inspect` showed 0.813mm. `thickness: Length = 1.6 * mm` worked. See stuck point 3.
8. **Too deep a countersink.** I first gave the wall screws a countersunk #8 head (2.54mm deep) in a 2.5mm floor. No check flagged it. I noticed it myself while reading the section render and changed to a pan head.
9. **I thought the countersinks were the wrong way up.** In the section render they looked like they opened outside. Measuring `wall_screws.seat.center` showed they were right; I had misread the render.

## 3. Stuck points (most costly first)

1. **The docs say aicad can't model the air inside an enclosure, but `thermal.enclosure` exists.** `aicad help thermal` says "an enclosure's inside air ... not modelled". `aicad help --find thermal.enclosure` finds nothing. Believing the docs, I worked out the inside-air rise by hand (about 21K) and ran the network at 61°C as a workaround. Then `aicad help thermal.network` showed its signature with `enclosure=`, and `aicad help thermal.enclosure` explained it.
   - **Cost:** about 6 calls and a wrong design path.
   - **Would have helped:** the thermal topic and `--find` should list `thermal.enclosure`, and the "not modelled" line should be removed.
2. **The thermal network has no solar load and no vent airflow.** I stated the sun as `thermal.source(lid, 3.3W)`, worked out by hand (1000 W/m² x lid area x 0.4 absorbed). I worked out by hand that a few small vents would remove under 0.1W at this size; `flow=` takes m³/h but nothing derives it from vent openings.
   - **Would have helped:** a `thermal.solar(face, irradiance, absorptivity)` and a vent-flow helper (stack effect from opening area and height).
3. **Kit classes are inconsistent and silent about params.** On `rf.PatchArray`, `freq`, `elements` and `margin` work as plain class attributes. `thickness` must be annotated (`thickness: Length`), or it is silently ignored. `margin` takes one length, not one per axis. `aicad help rf.PatchArray`, `aicad help PatchArray` and `aicad help aicad.kits.rf.PatchArray` all answer "no exported name", so I couldn't read the class's fields.
   - **Would have helped:** `aicad help rf.PatchArray` listing its fields; refusing an unannotated attribute that shadows a param; a per-axis margin.
4. **The `rf.PatchArray` board has no mounting holes and no way to add them.** I worked around it by overriding `build()`, calling `super().build()`, and cutting with a patterned `Tool`. That took four tries:
   - `Cut` from the outer assembly was refused (encapsulation).
   - A Tool whose body was `at_each` cylinders failed (invalid-solid, 2 separate solids).
   - `xyz(z=...)` off the origin plane was refused (bad-point).
   - Placing the cylinder inside the Tool with `.at(0, 0, -z)` worked.

   The kit also has no feed: no coax or probe position.
5. **No radome model.** The patch radiates through 3.2mm of PETG (εr about 2.5 to 3) with a 3mm air gap. That alone likely pulls the resonance down by tens of MHz, probably more than the ±40 MHz I allowed. `rf.detune_ok`'s 4MHz covers only temperature and strain. `aicad help rf` does list a radome as not modelled.
6. **The RF figures look odd.** The E-plane half-power width is 170 to 175°, where a real single patch is about 90 to 110°, and the sidelobe figure prints as "-300.00 dB" for a single element. The 54mm ground plane's finite size isn't modelled either.
7. **The default heatsink figures are pessimistic.** The clip-on heatsink in the sealed box came out at 118 to 241°C, an implied 40 K/W against the maker's typical 20 to 25 K/W. That decided the redesign to an outside heatsink, so the default h of 5 W/m²K (2.5 to 10) on small fins matters.
8. **A whole build reports "ok" while declaring analysis checks it hasn't run.** `aicad build` says "ok — 20 checks passed" and adds one line saying the thermal, growth and rf checks were not run. A whole build that runs everything (or a `--all` option) would avoid a false "ok".
9. **Small things:**
   - There is no catalogue cable gland, TO-220 package or heatsink; I wrote my own `PanelPart` and Parts.
   - `export --format stl --each --out exports/print` wrote to `exports/print/print/`.
   - `measure X.bbox` on a feature is refused, though `aicad help layout` says a feature measures as its faces in bbox().
   - The skill's `example/` resource isn't served by `aicad skill housing-electronics example`; I read `examples/enclosure` instead.
   - The heatsink isn't fastened (no screws or gasket modelled), and the regulator-to-pad bolt isn't modelled.

## 4. Slow steps

Nothing was slow. The four standard views at 1600x1200 took the longest. The other times, in seconds:

| Command | Time (s) |
|---|---|
| `aicad render ... --views iso,front,top,from-x-y+z --size 1600x1200` | 22.3 |
| `render --section` (each) | 7 |
| `render --explode` | 7.3 |
| `render --print` | 6.2 |
| `aicad build parts/enclosure.py` | 3.3 to 4.5 |
| `aicad analyse` (with the facet store) | 0.2 of analysis, about 3 wall |
| exports (STL, STEP) | about 2 each |

I ran about 12 whole builds of the enclosure and 3 of the board, plus about 8 `--only` builds and analyses.

## 5. Commands that failed

| Command | First line of the error | Fix |
|---|---|---|
| `aicad build parts/board.py` | `ambiguous-part  several parts: name one` | `__main_part__ = SensorBoard` |
| `aicad inspect scratch/ant.py` with `margin = (27mm, 23mm)` | `bad-part: margin takes a length over 0` | one length |
| `aicad build` with `Box(...).on(..., cut=True)` | `TypeError: Placeable.on() got an unexpected keyword argument 'cut'` | `Extrude(Sketch.rect(...).on(face), depth, cut=True)` |
| Build with `Cut(self.antenna.board, ...)` in the assembly | `encapsulation  Cut takes direct children` | moved into `Patch.build()` |
| Build | `invalid-solid  does not touch the body (result would be 2 separate solids)` | a Tool of one cylinder, patterned with `at_each` |
| Build | `bad-point  xyz(... z=-1.6mm) is 1.6mm off ... plane` | dropped z; shifted the cylinder inside the Tool |
| Build | `reference-cardinality  enclosure.lid.plate.top: expected 1 face, got 5` (the notches split it) | pillars on the `Datum.offset` |
| Build | `FAIL stack(pcb, board.pcb) ... inside board, which does not export it` | checked the board assembly instead |
| Build | `FAIL lid lip to the base's left wall is 95.7mm` | used `lip.right` (the lid is turned over) |
| Build | `FAIL screw_fits(M3x10) ... bottoms out` | M3x8 |
| Build | `FAIL screw_fits(M3x6) engages only 4.4mm` | M3x8 |
| Build | `FAIL no_interference(sink, base)` | window centred on the body's back |
| `build --only thermal` | `FAIL thermal.temps_ok(board.regulator) 234.0°C (126.1 to 479.8)` | an anodised heatsink, then `thermal.enclosure`, then the outside heatsink: 62.9°C |
| `aicad help rf.PatchArray` | `is no help topic and no exported name` | read `aicad help rf` instead |
| `aicad measure ... wall_screws.seat.bbox` | `not-measurable: bbox is a property of parts` | `.center` |

## 6. Renders and exports

**Renders** (`project/renders/`):
- whole: `enclosure-iso.png`, `-front.png`, `-top.png`, `-from-x-y+z.png`
- sections: `enclosure-right-section-yz-m20mm.png` (through the regulator, window and heatsink), `enclosure-front-section-xz-6.5mm.png`
- exploded: `enclosure-explode-iso.png`
- lid in its print pose: `enclosure.lid-print-iso.png`

**Exports** (`project/exports/`): `print/enclosure.base.stl` and `print/enclosure.lid.stl` (the printed parts only), and `enclosure.step` (10 products, 7 instances).

**Honest look:** the closed box looks right.
- The gland hole is a teardrop in the -y wall.
- The heatsink fins stand outside the +y wall, and its pad meets the regulator through the pointed window.
- The section shows the board on its standoffs and the antenna on its pillars under the lid. The lip sits just inside the wall, clear of the bosses.
- The exploded view is readable: lid with antenna, board, heatsink pulled off +y. But it reports an overlap between the regulator and the lid along the explode path, and it keeps the antenna with the lid rather than separating it.
- The lid's print pose looks right: plate on the bed, lip and pillars up, countersinks opening onto the bed.

**What a real build would still need:**
- a gasket for the lid joint and the heatsink window (no seal is modelled, so the outdoor rating is unchecked)
- screws holding the heatsink to the wall
- the antenna's feed cable
- a check of the radome's detuning, which I expect is the antenna's largest real error
