# R1: router drive parts and the tool tip — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give the agent the bought parts a desktop CNC router is made of, each an envelope with sourced data and checkable holes (ball screws, nuts and BK/BF/FK/FF supports, Misumi couplers, rated rails, spindles, collets and cutters with a tool tip, T-slot extrusions with T-nuts and brackets, NEMA 23 by model with pull-out curves by supply and a brake, drag chains, rated feet); the checks a ball-screw drive needs (`mech.BallScrewPair` and `drives`' speed, thrust and holding rules, `supply=`, `force=`, `counter=`); the cut (`cutting_force`), three-axis travel (`turns` over N slides with `allow=`), the working area (`covers`) and the feet (`feet_ok`); `examples/router`; and the help and skills that teach them.

**Architecture:** Every new bought part follows D1's pattern: a frozen `_BoughtIn` spec of `Sourced` values in a pure data module (`aicad.parts.screw_data`, `frame_data`, `tool_data`; `data` and `drive_data` extended), a `Part` drawing its envelope with ports, and catalog registration through each module's `ITEMS`. A maker's off-ISO hole is a `hole.clearance(screw, d=, cbore=)` of fit `"stated"`, so `screw_fits` and `reach` read every bought part's holes. `drives` on a screw drive expands into four results (`Drives.expanded()`, run by `kernel.measure._run_part_checks`): the torque (the motor's pull-out by supply, external force, counterbalance, screw inertia, rail friction), and the speed, thrust and holding rules (`kernel.sizing`). `turns` generalises G2b's two-slide rectangle to N slides (each pair's lines the product of each slide's `grid_lines`), shifts an allowed sacrificial part by its depth along the cutter's tip (`kernel.measure._allowed`), and moves a drag chain's loop at half its slide's travel. `covers` and `feet_ok` are new declarations measured in `kernel/covers.py` and `kernel/feet.py`. In `holds`, a part with a `catalog_section()` (an `Extrusion`) is its catalog section, never a slice (`kernel.members.catalog_region`).

**Tech Stack:** Python 3.14, build123d 0.13 / OCP 8.0.1 (kernel only: nothing new beyond `gp_Trsf` for the allow shift and `Bnd_Box` bounds), numpy (the frame solver), the aicad CLI and MCP server, pytest.

**Spec:** `docs/superpowers/specs/2026-10-12-aicad-r1-router-drives-design.md` (binding). Research: `docs/superpowers/research/reports/Router drive parts and tool tip.md` and its notes in `docs/superpowers/research/research_notes/Router drive parts and tool tip/` (`ball_screws.md`, `linear_guides.md`, `spindles_and_tools.md`, `frame_motors_chains.md`, `cutting_forces_and_stiffness.md`). Code map: `.superpowers/sdd/r1-codemap.md`. The probe: `docs/superpowers/practice/router-probe/` (`BRIEF.md`, `project/`, `project/REPORT.md`). Model for style: `docs/superpowers/plans/2026-10-11-aicad-a1-subassemblies.md`.

## Measured while planning (2026-10-12, OCCT 8.0.1, `uv run python tools/quiet.py`)

Scratch scripts and a prototype checkout in the planner's scratchpad, not kept. The code of Tasks 1 to 10 and 12 ran together in that checkout: every new test file below but Task 11's passed there (177 tests in 15 files), and so did these existing files, with the pin edits each task lists: `tests/parts/` (all), `tests/holes/` (all), `tests/mech/` (all), `tests/structure/` (all), `tests/reach/` (all), `tests/cards/` (all), `tests/kernel/` (all), `tests/core/` (all), `tests/addressing/` (all), `tests/layout/` (all), `tests/threads/` (all), `tests/skills/` (all), `tests/test_catalog.py`, `tests/test_meta.py`, `tests/test_project.py`, `tests/test_errors.py`, `tests/test_message_values.py`, `tests/test_process.py`, `tests/test_skills.py`, `tests/test_mcp.py`, `tests/test_m2c_examples.py`, `tests/test_plotter_axis.py`, `tests/test_plotter.py`, `tests/test_build.py`, `tests/test_codes.py`, `tests/test_schema.py`, `tests/test_cli.py`, `tests/test_examples.py` and the discovery tests (`tests/test_*discovery*.py`). Task 11's example was not built (Task 12's README line for it is a draft to rewrite from the built router); the after-probe (Task 13) is the controller's.

1. **The research's worked numbers** (spec §7), from the prototype's `screw_data` functions and checks:
   - an SFU1204 (Hiwin's root 9.792) over 450mm fixed-supported: critical speed **7,302rpm**; DN limit **4,082rpm** (50,000 / 12.25); buckling **4.54kN**; yield 11.1kN; (Batch 7, audit m2: the 7,302rpm is on Hiwin's 9.792 root; R1 uses the research defaults table's 9.7 typical root for the clone, which gives 7,233rpm and 4.37kN buckling, 10.9kN yield, over 450mm.)
   - 3.5kg on a vertical 1204 (η2 0.902 at μ 0.01): **19.7mN·m** back-drives it; a 2.26N·m motor stalls it at **3.23kN** (η1 0.911), past a BK10's 3.1kN;
   - the probe's Y axis (an SFU1204 on BK10/BF10, a 1.03kg table on four MGN12H, a 23HS22-2804S, 1000mm/s², 100mm/s = 1500rpm): **108mN·m needed**; available 75.3mN·m at 24V (fails), 169mN·m at 48V (the 45V curve, passes), 471mN·m at 75V; speed rule 1500rpm against a critical speed of 8,648rpm over the supports' 414mm and the DN's 4,082rpm; stood up, its table falls with 5.8mN·m (10.1N); a PKP268D28AA warns `stall-thrust` (3.24kN into the BK10, 2.26N·m over the slit coupler's 2N·m);
   - `cutting_force` reproduces the research's table to its rounding: 2.35, 8.99, 12.91, 17.38, 26.07, 34.76N (kc 985, 941, 1,126, 273, 273, 91N/mm²), and Sienci's maple slot 35.80N, 14.06N along the feed.
2. **Holes:** a NEMA 23's Ø5.0 flange holes take an M4 (`screw_fits(M4, 16*mm, ...)` passes, an M5 is refused), and `reach` reads them; the BK10's Ø6.6 under Ø10.8 x 5 takes an M6x35 7.5mm into a tapped base (27.5mm grip); a #6-32 (3.5052mm) is refused by the MGN12 rail's Ø3.5 and an M2.5 passes; every bought part's holes name their screw (NEMA 23, T8, KFL08, KP08, SC8UU, SC10UU, SK8, the Uno, the Keystone 720, the MGN12 rail).
3. **Extrusions:** each profile's envelope (outline less its slots' channels) at its effective density weighs Misumi's kg/m within 0.2% (499.2g against 500g a metre for a 2020); `holds` on a 300mm 2020 post with 10N at its top: 0.177mm against F·L³/(3·E·I) = 0.176mm (Hydro's 69GPa, Misumi's 7,420mm⁴), its record "J 742mm⁴ (catalog)", 0.18s; a corner of two 2020s, an HBLFSN5 and two HNTT5-5 nuts: both M5x10 pass `screw_fits` into the through-tapped nuts and `reach`.
4. **Tools:** stickouts 45.5mm (#201 in an ER11), 20.1mm (#102 in an ER11), 47.5mm (#211 in an ER16); every head weighs its catalogue mass within 5% (a 45mm nose added); a DC52 head with an ERM11 and a #201 puts the tip 90.5mm below the clamp band.
5. **Travel:** a three-slide mill (x carries a pin, y a spoilboard, z the pin) sweeps in 0.1 to 0.2s; a tower that x and y meet fails `turns(self, [x, y, z])` at the same position and location as the two-slide rectangle ("at head at 28.75mm, table at -40mm", (25.0, -7.5, 62.5)); the pin 1mm into the board fails, passes with `allow=[(pin, board, 2*mm)]`, fails with 0.5mm, named. `covers` of a 120mm board over ±40mm slides: short 20mm on each side; over ±70mm: 10mm to spare on each. A drag chain's bend (R38, 300mm stroke) meets a post at 210mm at exactly half the carriage's travel (124.863mm) and clears one at 260mm (a full-speed loop would not).
6. **Feet:** 16.1kg on four 1.5in 50-duro Sorbothanes: 4.02kg each, within 3.18 to 6.35kg; the mass 90.3mm off centre: 2.0kg and 6.03kg (W/n plus the offset's share by lever), warning `foot-load`.
7. **Existing tests that change** (each listed in its task with its reason): the NEMA 23's screw (`tests/parts/test_data.py:29`, `tests/cards/test_nema_motor.py:9` and `:173`), the rail's hole (`tests/parts/test_bodies.py:195`), the refusals' size lists (`tests/parts/test_data.py:44`, `:47`), the catalog's lookups (`tests/test_catalog.py`, `tests/holes/test_catalog.py:99`, `tests/cards/test_wood_screws.py:547`), M8 (`tests/test_project.py:373`), the materials (`tests/test_process.py:151`, `:215`), a declared NEMA 23 (`tests/mech/test_sizing.py:235`), a foot's catalog line (`tests/parts/test_drive_data.py:159`), the warnings that are not lints (`tests/kernel/test_m2d_lints.py:441`), the structure area's names (`tests/test_e1_discovery.py:61`), and main spec §4.2 (`tests/test_meta.py` reads it). Nothing else changed in the files above. (A first try named the couplers `COUPLER_OLDHAM20_...` and the NEMA 23s `NEMA23_M2222`: `aicad catalog m2` then listed them among the M2 screws, `tests/layout/test_catalog_allow.py`; the names took an underscore instead of a pin edit.)
8. **Test times** (cold): the new files take 0.1 to 6s each (`tests/mech/test_r1_drives.py` 6.1s, the slowest: seven builds of a ball-screw axis); no new test builds a whole machine except Task 11's.
9. **No OpenCascade misbehaviour found while planning** (next free ID: OCCT-049).

## Decisions made while planning

Where the spec is open, or conflicts with the code or with what was measured, this plan decides. Each keeps the spec's principles: bought parts are sourced envelopes, every mounting hole is checkable, the agent states the cut.

*Holes and the bought parts' screws (Task 1)*

1. **A maker's hole is `hole.clearance(screw, d=, cbore=)`, fit `"stated"`** (the spec's "a stated hole diameter, not a new hole kind"). `d` is the maker's diameter (default ISO 273 normal when only `cbore` is given), `cbore=(diameter, depth)` its counterbore (a socket head; it keeps the `under seat` check a profile-made counterbore has, as the rails' had). It takes no `fit=` and no `recess=`, and refuses a `d` that does not pass its screw. `screw_fits` passes any screw thinner than `d` through a stated hole (the hole is the maker's, not a fit for one size) and names the screw it is for otherwise.
2. **The NEMA 23's screw is M4, not M5.** Novanta's Ø5.0 ±0.25 equals M5's nominal diameter (the research): an M5 does not clear it at tolerance. `NEMA23.screw`, the `nema_motor` card (`face(23).screw`, its `M4_TYPICAL` source, its `SCREWS_23` convention) and the tests pinning M5 change with it. The holes are drilled from the flange's back (`back_frame`): the head sits behind the flange, its shank goes into the plate (a body face there is split by the relief stack).
3. **Holes come from a spec's own `screw` field.** `FlangeNutSpec` (default None; the T8's M3), `ShaftSupportSpec` (M5), `BearingBlockSpec` (SC8UU M3, SC10UU and SC12UU M4), `PillowBlockSpec` (KFL08 and KP08 M4), `BoardSpec` (M3) and NEMA 23 (M4) gain one, a `Sourced`-labelled typical where no maker names the screw (`data.SCREW_FOR_HOLE`, `NEMA23_SCREW`). The flange nut draws its spec's holes (its `hole_d`, `pcd`, `holes`), not a fixed M3 (the probe's SFU nut bug). A spec of your own with `screw=None` keeps bare holes; `screw_fits` and `reach` then name the field to add (`PillowBlockSpec(..., screw=M4)`).
4. **The rail's holes are HIWIN's Ø3.5 under Ø6.0 x 4.5, stated**, not ISO 273's loose M3 (3.6): the pin `tests/parts/test_bodies.py:195` changes (r 1.8 to 1.75). The rail screw's length (M3x8 against M3x10) is `screw_fits`' to settle by engagement.
5. **A Keystone foot's hole is one stated feature** (its hole and its counterbore from below), so `screw_fits` and `reach` read it; the separate counterbore feature goes.

*The ball-screw drive's parts (Task 2)*

6. **Ratings: the lower published value is the default, the other noted** (`ca_alt`, `c0a_alt`): Phidgets' 5.8/11.1kN for an unbranded SFU1204 (TBI's own 8.85/18.48), Hiwin's rolled 860/1,760kgf (16x5) and 1,280/2,410kgf (20x5) against TBI's. Diameters are Hiwin's (pitch 12.25, root 9.792 on a 12x4); TBI publishes neither. (Batch 7, audit m2: the 12x4's root is the research defaults table's 9.7, typical, derived: Hiwin's rounded down for a clone's 2.5mm ball; 7,233rpm and 4.37kN over 450mm.)
7. **Play is the larger maker's** where they differ: 0.05mm (THK, TBI) for a 12mm screw, 0.08mm (TBI) for 16 and 20mm (THK allows 0.1 for 14 to 28: noted). Lead error C7, ±50µm per 300mm.
8. **The BK10's bearing journal is THK's 39mm** (TBI and Hiwin draw 36): `BallScrew(..., journal=36*mm)` for a clone. Support units are THK's envelopes; the BK10's 3.1kN permissible axial load is THK's (TBI's rigidity column is mislabelled: THK's 65N/µm).
9. **A ball nut is DIN 69051 form B with six holes** at TBI's pattern (0, 45, 135, 180, 225, 315deg, two flats across y), each a stated hole for its screw (X 4.5: M4; 5.5: M5; 6.6: M6; `NUT_SCREW`, typical).
10. **Couplers: Misumi's clamping slit, Oldham and jaw couplings** with their rated torque, torsional stiffness and misalignment; `coupler(d1, d2, kind)` picks the highest rated with the bores (the 25mm class, 2N·m), `od=` a class, `spider=` a jaw's (red, the stiffer, by default). The hobby helical coupler gets Misumi's CPLCN20 rating (1N·m, 170N·m/rad), labelled typical. A clamped coupler's `set_a`/`set_b` carry its cap screw (DIN 912's key), not a set screw.

*Rails (Task 3)*

11. **Ratings from HIWIN's tables** (C over 50km, C0, M0X, M0Y = M0Z, radial rigidity by preload class, mass); `CarriageSpec.stiffness(preload)` refuses a class the block is not sold in. MGN15, HGR15 and HGR20 are new; the HG blocks' rails take M4 and M5. HIWIN publishes radial rigidity only: lateral and reverse are not carried (R2's).

*Spindles, collets and cutters (Task 4)*

12. **A spindle's nose is a parameter where no maker publishes it:** `Spindle("DC52_500W")` without `nose=` is refused, naming it and "measure yours"; the Kress 800's 27.7mm comes from its drawing. Its nose diameter is the nut's (typical for a trim router, 25mm).
13. **What a collet holds:** the least of the collet's length and the cutter's shank (no flutes inside), REGO-FIX's ranges (a DIN ER11 ends at 7.0mm: an 8mm shank is refused, naming an ER16, ER20 or the named vendor collet `C3D_ER11_8`); a trim router's collet depth is unpublished: Bosch's 20mm least insertion. The tip is the nut's face less the stickout.
14. **Each head weighs its catalogue mass** through an effective density over its modelled body (`process.MATERIALS["spindle_<name>"]`); a power unit `W` joins `aicad.core.units` (`power_in`, `power_out`).

*The frame (Task 5)*

15. **An extrusion is its envelope with its slots as straight channels** (its slot's opening wide, `slot_depth` deep, typical), at an effective density that weighs Misumi's kg/m; in `holds` it is its catalog section (Misumi's A, Ix, Iy; J = 0.1 of its smaller I, labelled typical: no maker publishes Misumi's It; item's and Bosch's ratios are 0.097 to 0.15), never a slice (a slice would read the centre bore as a closed cell). Its material is EN AW-6063 T5 (Hydro: E 69GPa, G 26GPa, Rp0.2 130MPa), the conservative alloy of the T-slot families; `structure.data.Metal` gains a maker's `g`.
16. **M8 joins the catalog** (ISO 4762, ISO 4032, ISO 261, ISO 273, DIN 974-1): a 30-series profile's end tap and an M8 rubber mount need it.
17. **A T-nut is its core** (its slot less 0.4mm wide, 10 or 12mm long, its slot's depth less 0.2 tall: typical), tapped through, flush at the mouth; its wings under the lip are not modelled. **A bracket is an L envelope** (typical) carrying Misumi's allowable load per bracket (maker); a check comparing a joint's load with it is R2's (`joint_ok`).

*NEMA 23 (Task 6)*

18. **NEMA 23 by model:** 23HS22-2804S, 23HS30-2804S, PKP268D28AA, PKP268D28M-L (braked), M-2222-3.0 and M-2231-3.0, each with its length, shaft, holding torque, rotor inertia and pull-out curves at 24, 45 and 75V (Novanta's, read by eye at 300, 600 and 1200rpm, ±10%). A model with no curve of its own takes its closest electrical twin's (the 23HS22 the M-2222's, the 76mm motors the M-2231's: typical, labelled). `Nema(23, torque=, inertia=)` takes the lower of Novanta's two curves (typical) and so needs a supply.
19. **`supply=` is a plain number of volts** (`drives(..., supply=48)`), not the spec's `48*V`: aicad's units have no electrical dimension, and adding one for a single argument is not worth a unit system change. The curve read is the highest at or under the supply (45V for 48V: torque rises with voltage, so the lower is conservative); past its last reading (1200rpm) it falls as 1/speed (Gecko) to twice that, then is refused. A NEMA 17's MOONS curves are 24V: a supply under 24V is refused, any above reads them.
20. **A brake is `Nema(..., brake=)`** (a torque) or the braked model (its brake typical: the holding torque; the research read its length and inertia, not its brake torque).

*The cut (Task 7)*

21. **kc is 2730/K exactly** (273 and 91N/mm²; the spec's 270 and 90 are the research's rounding); the slot means are the research's design ratios (radial 0.5, axial 0.3 of F̄t; Rubeo and Schmitz's 6061 bracket them). The spindle's power cap P/vc is reported, not applied ("the spindle stalls: a lighter cut"). `cutting_force` lives in `aicad.parts` (`from aicad.parts import cutting_force`): it reads a cutter and a spindle. It returns a `Cut` (its `str` the working, the source and the spread); no force is assumed anywhere.

*The drives checks (Task 8)*

22. **`force=`, not the spec's `load=`:** `drives`' second argument is already its `load` (the motion it drives). `force=` takes a force (all of it along the slide: conservative) or a `structure.Load` (its component along the slide: a stated cutting force at the tip).
23. **A screw drive gives four results**, `drives(motor)` (the torque; a ball screw's accuracy reported in it), `drives(motor): speed`, `: thrust`, `: holding`, so a failure names its rule (`Drives.rule`, `Drives.expanded()`, expanded before measuring). A belt drive gives one, as before. Existing lead-screw drives (examples/stage, tests) gain three passing results; their first result is the torque, as before.
24. **A ball screw needs its supports** (`mech.BallScrewPair(screw, nut, supports=(bk, bf), coupler=)`): without them the speed rule fails naming them. A lead screw's are optional (D1's stands have none): its speed rule passes "unchecked".
25. **The lengths:** critical speed over the span between the two supports' bearings (THK eq. 7, λ2 with 0.8 in it; a single fixed support: to the screw's far end, fixed-free); buckling over the fixed support to the farthest nut position (THK eq. 5, 0.5 in it) and the root's yield (116·dr²); L/d over TBI's 70 noted. Over a critical speed, the DN limit (50,000 rolled, TBI's) or buckling fails.
26. **The crash case warns, `stall-thrust`:** the stall thrust (2π·T·η1/l) over the fixed support's permissible axial load, or the holding torque over the coupler's rating. It is a crash, which a driver's current limit answers; buckling under the running peak thrust fails.
27. **Holding (the research's proposed rule):** a level slide passes; off level, a counterbalance at least the weight along it passes, a self-locking lead screw passes (its lead angle under its friction angle, shown), a brake of at least twice the back-driving torque passes; else it passes with warning `backdrives`, naming the torque and both fixes. No credit for the nut's drag or the motor's detent.
28. **Friction on rails is HIWIN's μ 0.004 plus each block's seal drag** (a generic miniature guide's 0.2, 0.6, 1.2N by size, HG 2.0N: typical), replacing THK's 0.003 alone. A screw part's own inertia (m·d²/8 from its measured mass) joins the acceleration torque. A counterbalance subtracts from the weight in the torque rule.

*Travel and reach (Task 9)*

29. **N slides:** each pair is swept along the motion it has relative to the other; a pair two or more slides move sweeps the last of them over its whole range on lines of the others, each slide's lines picked by G2b's `grid_lines` from the pair's boxes, the lines their product; the other slides stay where built. The slides are taken square to each other, as the rectangle's were.
30. **`allow=[(cutter, part, depth)]` shifts the allowed part away from the cutter by `depth` along the cutter's `tip` direction before measuring that pair**, so contact up to the depth is clear and deeper is a collision, named ("enters board deeper than the 2mm allowed"). A passing sweep says what it let through. Every other pair is unchanged.
31. **`covers(tip, area, by=[slides], on=)`:** the area is a face port (its face's own extent) or two `xyz` corners on one plane; each slide adds its range along the area's two in-plane axes (the checking assembly's axes nearest them), + when it moves the tip's part (or an assembly holding it), − when it moves the area's; a slide that only moves along the area's normal (a Z over a table) is named as not crossing it. The shortfall is named per side with the slides to lengthen.

*Chains and feet (Task 10)*

32. **A drag chain is its bend**, a half ring of its outer section round its radius (the runs are not modelled: keep their tray clear), its length igus' L = S/2 + K in whole links (a generic chain's K = π·R + 2·pitch, its pitch a parameter). `Slide(chains=[...])` rolls its loop at half the slide's travel, in `turns` (against still parts and the slide's own) and in `Slide.to()`.
33. **Rated feet:** Sorbothane's hemispheres (1.5 to 2.5in, 50 and 70 duro, self-adhesive), Newport's M-SA2-FT-70 (M6 stud, 8 to 12kg) and RS PRO's 1264314 (M8 stud, up to 54.56kg, typical). A stud foot carries its thread as `screw` (the part it holds is tapped for it); it has no hole of its own. A Bumpon or Keystone foot has no rating: `feet_ok` refuses it, naming rated feet (the research's "refuse").
34. **`feet_ok(self)` shares the built machine's weight over its feet as equal-stiffness springs under a rigid machine** (R_i = W(1/n + d_i·A⁻¹e)): over a window fails, under it warns `foot-load`, feet in a line or a negative share (it tips) fail. The machine is read as built; over the slides' ranges and a cutting load is R2's.

*The example and help (Tasks 11, 12)*

35. **`examples/router` is described, not written** (as A1's plotter was): its parts are the probe's design rebuilt on R1's bought parts; its sizes are a starting point with the rule for when the build disagrees.
36. **Two new help topics, `cutting` and `screws`**, rather than a section in `belts` (the belts page is GT2's); the skill gains no Check item (it has 12, the cap): `drive-sizing`, `stroke` and `bought-in` grow a clause each, and a router section joins its steps. The machining-parts skill already points to `out/machine/` STEP files (step 7): it gains a line for a router's plates.

## File structure

- **Pure, new:**
  - `src/aicad/parts/screw_data.py`: `BallScrewSpec`, `BallNutSpec`, `FixedEnd`, `FloatingEnd`, `EndSupportSpec`, the SFU screws, nuts and BK/BF/FK/FF units, the efficiency, speed, buckling, yield, stall and back-drive functions (Task 2).
  - `src/aicad/parts/ballscrews.py`: `BallScrew`, `BallNut`, `EndSupport` (Task 2).
  - `src/aicad/parts/tool_data.py`: `ColletSpec`, `EndMillSpec`, `ToolSpec`, `stickout` (Task 4).
  - `src/aicad/parts/tools.py`: `Spindle`, `EndMill` (Task 4).
  - `src/aicad/parts/frame_data.py`: `ExtrusionSpec` and Misumi's profiles, `TNutSpec`, `BracketSpec` (Task 5); `ChainSpec` and igus' chains (Task 10).
  - `src/aicad/parts/frame.py`: `Extrusion`, `TNut`, `Bracket` (Task 5); `DragChain` (Task 10).
  - `src/aicad/parts/cutting.py`: `cutting_force`, `Cut`, `CUT_MATERIALS` (Task 7).
  - `src/aicad/kits/mech/covers.py`: `covers`, `Covers` (Task 9).
  - `src/aicad/structure/feet.py`: `feet_ok`, `FeetOk` (Task 10).
- **Pure, modified:**
  - `src/aicad/hole/make.py`: `clearance(..., d=, cbore=)`, `_stated` (Task 1).
  - `src/aicad/checks.py`: `screw_fits` on a stated hole, `screw_field_hint` (Task 1); `RigidSweep.allow` (Task 9).
  - `src/aicad/access.py`: `reach`'s refusal names the spec field (Task 1).
  - `src/aicad/parts/data.py`: screw fields, `NemaSpec` sources (Task 1); couplers (Task 2); rails and carriages (Task 3); `NemaSpec.model`, `.brake`, `nema(..., model=, brake=)` (Task 6).
  - `src/aicad/parts/drive_data.py`: `BoardSpec.screw` (Task 1); `MotorTorque.curves`, `.twin`, `supplies`, `at_supply`, the NEMA 23 models and curves (Task 6); `MU_RAIL`, `RAIL_SEAL` (Task 8); rated feet (Task 10).
  - `src/aicad/parts/linear.py`, `rotary.py`, `screws.py`, `boards.py`, `motors.py`: holes from the spec's screw (Task 1); `motors.Coupler` (Task 2); `motors.Nema(model=, brake=)` (Task 6).
  - `src/aicad/parts/__init__.py`: the new modules and parts (Tasks 2, 4, 5, 7, 10).
  - `src/aicad/cards/nema_motor.py`: NEMA 23's M4 (Task 1).
  - `src/aicad/catalog/data.py`, `src/aicad/catalog/__init__.py`: M8 (Task 5); `all_items` reads the new data modules (Tasks 2, 4, 5).
  - `src/aicad/core/units.py`: `W` (Task 4). `src/aicad/__init__.py`: `W` (Task 4), `M8` (Task 5), `feet_ok` (Task 10).
  - `src/aicad/process.py`: spindle (Task 4) and extrusion (Task 5) densities.
  - `src/aicad/structure/data.py`: `Metal.g`, EN AW-6063 (Task 5). `src/aicad/structure/__init__.py`: `feet_ok` (Task 10).
  - `src/aicad/kits/mech/slide.py`: `BallScrewPair`, `LeadScrewPair(supports=, coupler=)`, `support_kind` (Task 8); `Slide(chains=)`, `Slide.half` (Task 10).
  - `src/aicad/kits/mech/sizing.py`: `Drives.supply` (Task 6); `.force`, `.counter`, `.rule`, `expanded()` (Task 8).
  - `src/aicad/kits/mech/checks.py`: N slides, `_allow` (Task 9); chains (Task 10).
  - `src/aicad/kits/mech/__init__.py`: `BallScrewPair` (Task 8), `covers` (Task 9).
  - `src/aicad/diagnostics.py`: `backdrives`, `stall-thrust` (Task 8), `foot-load` (Task 10).
- **Kernel, new:** `src/aicad/kernel/covers.py` (Task 9); `src/aicad/kernel/feet.py` (Task 10).
- **Kernel, modified:**
  - `src/aicad/kernel/members.py`: `catalog_region`, `build_member(..., g=)` (Task 5). `frame_model.py`: passes G (Task 5). `structure.py`: the catalog section's words (Task 5); one `Drives` result in a load case (Task 8).
  - `src/aicad/kernel/sizing.py`: `_pullout` by supply, `_no_curve`, `_supply_fix`, `_given` (Task 6); `_Axis`, `_axis`, `_external`, `_torque_rule`, `_screw_inertia`, `_span`, `_speed_rule`, `_thrust_rule`, `_holding_rule`, the ball screw in `_drive`, rail friction (Task 8).
  - `src/aicad/kernel/measure.py`: `expanded()` (Task 8); `_grid_sweep` over N slides, `_allowed`, `_allow_note`, the allow failure, the `Covers` dispatch (Task 9); the `FeetOk` dispatch (Task 10).
- **Example:** `examples/router/` (Task 11).
- **Help, skills, README (Task 12):** `src/aicad/parts/help.py` (new: `screws_text`, `cutting_text`), `src/aicad/help_pages.py` (`TOPICS`), `src/aicad/mcp_server.py` (the two resources), `src/aicad/cli.py` (the help line), `src/aicad/skills/building-mechanisms/SKILL.md`, its `resources/decisions.md`, `src/aicad/skills/machining-parts/SKILL.md`, `tests/skills/recipes.py`, `README.md`. The catalog's kinds come from the specs' `kind` and `aliases`: nothing to register.
- **Tests, new:** `tests/holes/test_r1_bought_holes.py` (1); `tests/parts/test_r1_ballscrews.py` (2); `tests/parts/test_r1_rails.py` (3); `tests/parts/test_r1_tools.py` (4); `tests/parts/test_r1_frame.py`, `tests/structure/test_r1_extrusion.py` (5); `tests/parts/test_r1_nema23.py`, `tests/mech/test_r1_supply.py` (6); `tests/parts/test_r1_cutting.py` (7); `tests/mech/test_r1_drives.py` (8); `tests/mech/test_r1_turns.py` (9); `tests/mech/test_r1_chains.py`, `tests/structure/test_r1_feet.py` (10); `tests/test_router.py` (11); `tests/test_r1_discovery.py`, `tests/skills/test_r1_recipes.py` (12).
- **Tests, edited:** listed in each task, with the reason.
- **Docs:** main spec §4.2 (Tasks 8, 10); the R1 spec's Outcome, the roadmap, main spec §10 (Task 13); `docs/superpowers/occt-issues.md` only if OCCT-049 is found.

## Global Constraints

From the spec (verbatim):

- "**Bought parts are envelopes with sourced data.** A spindle, a router, a ball screw or a rail is drawn as its outside, with its ports, mass and ratings. Its insides are not modelled. Every number names its source. Where makers disagree, the conservative value is the default and the other is noted. Where nothing is published (a trim router's nose length, a spindle's stiffness), the value is a parameter the agent must give, or a labelled typical value. It is never a silent guess."
- "**Every mounting hole is checkable.** A bought part's holes carry a hole spec naming their screw. An off-ISO hole (the NEMA 23's Ø5.0) says its own diameter. `screw_fits` and `reach` read them as they read a printed part's."
- "**The agent states the cut.** aicad estimates the cutting force from the material, the cutter and the cut, and prints the coefficient's source and spread. The agent states which force it designs to. There is no hidden default."
- The spec's decisions: parts before stiffness (R2 has tip deflection); a stated hole diameter, not a new hole kind; extrusions use catalog sections in `holds`; no default cutting force; nose lengths are parameters.
- Out of scope (spec §6): tip deflection and the stiffness chain, springs in series, rail and screw stiffness in `holds`, extrusion torsion beyond the catalog's J, plates as parts, `reach` with a part removed, CNC lints, chatter; not planned: a modelled spindle, G-code or CAM, closed-loop motors, rack and pinion.
- Success criteria (spec §7) are pinned by the tests in "Success criteria → their tests or evidence".

Project rules:

- **Purity.** `aicad.core`, `aicad.checks`, `aicad.access`, `aicad.kits`, `aicad.structure` and `aicad.parts` are pure Python: they never import OCP or `aicad.kernel` (`tests/test_meta.py`'s `PURE`). All geometry is the kernel's (`src/aicad/kernel/`). The kernel never reads `._owner` or `._name` (`tests/test_project.py`).
- **Sourced or labelled.** Every number a part or a check uses is a `Sourced` value or a `Factor` on a `Source` (kind `maker`, `public`, `standard` or `typical`) with its URL; an assumed value's note begins "assumed:", a derived one says "derived"; a check's message or its record (`inputs`) names the source of every value it rests on. The research's defaults table (`Router drive parts and tool tip.md`, its last section) decides each conflict; a task that finds a value missing from the research stops and reports it rather than inventing one.
- **Messages name the fix.** User-facing messages are read by AI agents: every refusal, failure and warning says what to do ("give it, drives(..., supply=48)", "a collet that holds it (an ER16 or ER20 ...)", "add a brake (Nema(..., brake=), or a braked model) or a counterbalance (drives(..., counter=) at least 10.1N)").
- **Values in messages.** No `!r` of a value in a model-layer message: `aicad.core.units.value_text` for a value of unknown kind, a Quantity's own `str()`; forces through `force_text` (the kernel's `_n`), torques through `mech.sizing.torque_text`, every other record value through `record_text`. No new rounding helper beyond the two-line ones the code below has.
- **Quantities.** Lengths are `Quantity` in `mm`, forces `N`, masses `g`; internals compute in floats (N, mm, N·m, g). Tests compare Quantities through their values with a tolerance (`assert q.value == pytest.approx(x)`), or by a message's text, never `==` on computed Quantities.
- **Old behaviour** is unchanged except where the spec changes it. Every edit to an existing test is listed in its task with its reason; no other existing test may change.
  - Pin edits a task makes because it adds an entry to a registry or a list (the catalog's lookups, the materials, the help's topics, the examples) are pre-ratified when the task lists them.
  - **If a test outside the task's list fails, stop and report it: the change is wrong, not the test.**
- **Errors.** Every refusal is an `AicadError` with a code (`PartError` `bad-part`, `HoleError` `bad-hole`, `ModelError` `bad-check-args`, `GearError`), at the user's line (`caller_source()`), naming the fix. No stray built-in exceptions (`tests/test_errors.py`).
- **Interfaces.** The CLI and MCP give the same text; the reply schema stays 1; JSON keys are only added.
- **OCCT.** Run OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` (next free ID: **OCCT-049**), with its Index row, in the same commit as its guard. Binding quirks are not misbehaviour: `Bnd_Box.Get()` does not convert in OCP, so use `CornerMin()`/`CornerMax()` (`kernel.faces.bounds`).
- **TDD.** Each task writes its failing tests first, sees them fail, then implements, then sees them pass.
- **Tests.**
  - Run with `uv run pytest <files> -q`, naming each test file explicitly: no globs, no braces, no directories (zsh: an unmatched glob empties the list and starts the full suite).
  - **Check the command's file list before running it.**
  - **No full-suite run inside a task**: the controller runs the only one, in Task 13, about 25 minutes. A task runs its own new test files plus the existing ones its "Files" list names.
  - Keep new tests fast: share built parts through module-scoped fixtures (`@pytest.fixture(scope="module")`); build the router once per test file (a router build is 45 to 60s cold).
  - Never run two suites at once. Sweep stray python processes of your own afterwards (`pgrep -fl python`, kill only those you started).
- **Scratch Python** (a probe, a timing) runs as `uv run python tools/quiet.py <script>`, in your scratchpad, never in the repository.
- **Size caps.** Each `SKILL.md` stays at 130 lines or fewer and 12 Check items or fewer (`tests/test_skills.py`).
- **Commits.** Local only, never push, on branch `r1`. Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Size.** Build the product; once a feature is correct and tested, stop. Evaluation is one after-probe session (Task 13), with no scored harness.

## Names used in every task

| name | where | task |
|---|---|---|
| `hole.clearance(screw, fit, seat, recess, *, d=None, cbore=None)`; `_stated(...)`; `MAKER_HOLE`; `HoleSpec.fit == "stated"` | `aicad.hole.make` | 1 |
| `screw_field_hint(holes) -> str` | `aicad.checks` | 1 |
| `screw: Bolt \| None` on `FlangeNutSpec`, `ShaftSupportSpec`, `BearingBlockSpec`, `PillowBlockSpec`, `BoardSpec`; `SCREW_FOR_HOLE`, `NEMA23_SCREW` | `aicad.parts.data`, `.drive_data` | 1 |
| `BallScrewSpec`, `BallNutSpec`, `EndSupportSpec`, `FixedEnd`, `FloatingEnd`; `SFU1204`..`SFU2005`, `NUT_1204`..`NUT_2005`, `BK10`..`FF15`; `ball_screw`, `ball_nut`, `end_support`; `efficiencies(lead, pitch_d, mu) -> (η1, η2, θ)`, `critical_speed(root, span, fixity)`, `dn_speed(pitch_d)`, `buckling(root, length, fixity)`, `screw_yield(root)`, `stall_thrust(holding, lead, η1)`, `backdrive_torque(force, lead, η2)`, `fixity(kinds)`; `MU_ROLLED`, `DN_ROLLED`, `SLENDER` | `aicad.parts.screw_data` | 2 |
| `BallScrew(name, length, *, fixed, floating, journal)` ports `bottom`, `float_shoulder`, `shoulder`, `motor_tip`, `centre`; `BallNut` ports `flange`, `screws`, Holes `holes`; `EndSupport` ports `base`, `axis`, `shoulder`, `screws`, Holes `holes` | `aicad.parts.ballscrews` | 2 |
| `CouplerSpec.torque`, `.stiffness`, `.lateral`, `.angular`, `.clamped`, `.spider`; `coupler(d1, d2, kind, od, spider)`; `COUPLER_KINDS`; `Coupler(d1, d2, kind, od, spider)` | `aicad.parts.data`, `.motors` | 2 |
| `RailSpec.mass_per_m`; `CarriageSpec.c`, `.c0`, `.m0x`, `.m0y`, `.m0z`, `.rigidity`, `.mass`, `.stiffness(preload)`; `MGN15`, `HGR15`, `HGR20`, `MGN15C`, `MGN15H`, `HGH15CA`, `HGH20CA`, `HGW15CC`, `HGW20CC` | `aicad.parts.data` | 3 |
| `ColletSpec`, `EndMillSpec`, `ToolSpec`; `collet`, `end_mill`, `spindle`, `stickout(cutter, holder, insert)`; `Spindle(name, nose=, nose_d=)` ports `clamp`, `nut`, `top`; `EndMill(name, collet=, insert=)` ports `tip`, `nut`, `top`, `.stickout`; `W` | `aicad.parts.tool_data`, `.tools`, `aicad.core.units` | 4 |
| `ExtrusionSpec` (`material`, `slots()`, `body_area()`), `extrusion(name)`; `Extrusion(name, length)` ports `slot_<side><k>`, `end_a`, `end_b`, `bottom`, `top`, `catalog_section()`; `TNutSpec`, `t_nut`, `TNut` ports `slot`, `screws`, Holes `thread`; `BracketSpec`, `bracket`, `Bracket` ports `face_a`, `face_b`, `screws_a`, `screws_b`, Holes `holes_a`, `holes_b`; `M8`; `catalog_region(b, sec, axis, s)`; `Metal.g` | `aicad.parts.frame_data`, `.frame`, `aicad.catalog`, `aicad.kernel.members`, `aicad.structure.data` | 5 |
| `MotorTorque.curves`, `.twin`, `.supplies()`, `.at_supply(rpm, supply) -> (fraction, volts, past)`; `Nema23Model`, `NEMA23_MODELS`, `nema23_model(name)`, `NEMA23_SHAPE`, `ROLL_OFF`; `NemaSpec.model`, `.brake`; `nema(..., model=, brake=)`; `Nema(size, ..., model=, brake=)`; `Drives.supply`; `_pullout(torque, rpm, supply)`, `_no_curve`, `_supply_fix` | `aicad.parts.drive_data`, `.data`, `.motors`, `aicad.kits.mech.sizing`, `aicad.kernel.sizing` | 6 |
| `cutting_force(material, cutter, *, fz, ap, ae, spindle=None, rpm=None, kc=None) -> Cut`; `Cut.ft`, `.feed`, `.across`, `.axial`, `.kc`, `.hm`, `.cap`, `.text`; `CUT_MATERIALS`; `RADIAL`, `AXIAL` | `aicad.parts.cutting` | 7 |
| `BallScrewPair(screw, nut=None, *, supports=(), coupler=None)`; `LeadScrewPair(..., supports=, coupler=)`, `.kind`, `.screw_part`; `support_kind(part)`; `Drives.force`, `.counter`, `.rule`, `.label`, `.expanded()`; `SCREW_RULES`; `_Axis`, `_axis`, `_external`, `_torque_rule`, `_screw_inertia`, `_span`, `_speed_rule`, `_thrust_rule`, `_holding_rule`; `MU_RAIL`, `RAIL_SEAL`; warnings `backdrives`, `stall-thrust` | `aicad.kits.mech.slide`, `.sizing`, `aicad.kernel.sizing`, `aicad.parts.drive_data` | 8 |
| `turns(..., allow=None)`; `_allow`, `_allowed_parts`, `_Grid(across, along, n, bent, rigid, others)`, `_Grid.moves(part, i) -> float`, `_listed`, `_line(s, others, n)`; `RigidSweep.allow`; `_allowed(bands, x, y, tx, ty)`, `_allow_note`, `_listed_names`; `covers(tip, area, *, by, on=None, name=None)`, `Covers`, `measure_covers` | `aicad.kits.mech.checks`, `aicad.checks`, `aicad.kernel.measure`, `aicad.kits.mech.covers`, `aicad.kernel.covers` | 9 |
| `ChainSpec` (`length(stroke, pitch)`), `drag_chain`, `IGUS_08_CHAINS`, `CHAIN_10X15`; `DragChain(name, stroke=, pitch=)` (`length`, `links`, `bend(position)`) ports `lower`, `upper`; `Slide(..., chains=)`, `Slide.half(position)`; `FootSpec.load_min`, `.load_max`, `.window()`; `SORBOTHANE_FEET`, `RATED_FEET`; `feet_ok(machine)`, `FeetOk`, `measure_feet`, `shares(points, centre)`; warning `foot-load` | `aicad.parts.frame_data`, `.frame`, `aicad.kits.mech.slide`, `.checks`, `aicad.parts.drive_data`, `aicad.structure.feet`, `aicad.kernel.feet` | 10 |

---

### Task 1: Stated holes and the bought parts' screws (model: sonnet)

**Files:**
- Modify: `src/aicad/hole/make.py` (`MAKER_HOLE`, `_stated`, `clearance(..., d=, cbore=)`).
- Modify: `src/aicad/checks.py` (`screw_fits` on a stated hole; `_holes_text` and the new `screw_field_hint`), `src/aicad/access.py` (`reach`'s refusal names the spec field).
- Modify: `src/aicad/parts/data.py` (`SCREW_FOR_HOLE`, `NEMA23_SCREW`, `_screw_extra`; a `screw` field on `FlangeNutSpec`, `ShaftSupportSpec`, `BearingBlockSpec`, `PillowBlockSpec`; NEMA 23's screw from the card), `src/aicad/parts/drive_data.py` (`BoardSpec.screw`).
- Modify: `src/aicad/parts/screws.py`, `linear.py`, `rotary.py`, `boards.py`, `motors.py` (each part's holes from its spec's screw).
- Modify: `src/aicad/cards/nema_motor.py` (NEMA 23's M4).
- Create: `tests/holes/test_r1_bought_holes.py`.
- Edit (pins, R1: NEMA 23's holes take an M4; the rail's holes are HIWIN's own Ø3.5): `tests/parts/test_data.py:29`, `tests/cards/test_nema_motor.py:9` and `:173`, `tests/parts/test_bodies.py:195`.
- Run also: `tests/parts/test_data.py`, `tests/parts/test_bodies.py`, `tests/parts/test_drive_bodies.py`, `tests/parts/test_catalog.py`, `tests/cards/test_nema_motor.py`, `tests/holes/test_screw_fits.py`, `tests/holes/test_spec.py`, `tests/holes/test_checks.py`, `tests/reach/test_reach.py`, `tests/reach/test_g2b_reach.py`, `tests/test_plotter_axis.py`.

**Interfaces:**
- *Consumes:* `aicad.hole.spec` (`HoleSpec`, `Segment`, `CheckSpec`, `HoleError`), the catalog's `clearance_table`.
- *Produces:* `hole.clearance(screw, fit="normal", seat=None, recess=None, *, d=None, cbore=None) -> HoleSpec` (fit `"stated"` when `d` or `cbore` is given; `spec.bore_d` the maker's diameter; `str(spec)` its call); `checks.screw_field_hint(holes) -> str`; a `screw` field on the five specs (and `NEMA23.screw is M4`), which every later task's parts follow: a bought part's holes are `clearance(s.screw, d=_plain(s.hole_d))` (with `cbore=` for a counterbore) when its spec names a screw, else bare.

Decisions 1 to 5 hold the why; Measured 2 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/holes/test_r1_bought_holes.py`:

```python
"""Bought parts' holes (R1 spec §1, §7.1): a maker's hole of a stated diameter (`hole.clearance(screw, d=, cbore=)`),
read by `screw_fits` (any screw thinner than it) and `reach`; each bought part's holes drawn from its spec's `screw`
(the flange nut's from its own data, not a fixed M3); a spec of your own naming no screw is refused naming the field."""
import dataclasses

import pytest

from aicad import M2_5, M3, M4, M5, M6, Assembly, Box, Datum, Holes, Part, build, hole, joint, mm, reach, screw_fits, xyz
from aicad.catalog import UNC6_32
from aicad.core.graph import ModelError
from aicad.hole import HoleError
from aicad.parts import (Board, BearingBlock, FlangeNut, Foot, Nema, PillowBlock, Rail, ShaftSupport, data,
                         drive_data)


def test_a_stated_hole_keeps_its_screw_and_says_it_is_the_makers():
    spec = hole.clearance(M4, d=5 * mm)
    assert (spec.purpose, spec.item, spec.fit, spec.bore_d) == ("clearance", M4, "stated", 5 * mm)
    assert str(spec) == "hole.clearance(M4, d=5*mm)" and spec.seat is None and spec.checks == ()
    text = spec.explain("cnc")
    assert "bore (M4, the maker's): the maker's drawing = 5mm" in text and "screw_fits passes any screw thinner" \
        in text


def test_a_stated_counterbore_is_its_own_size():
    """The BK10's Ø6.6 under Ø10.8 x 5 for M6 (THK A15-332): an M6 head (10mm across, 6 tall) stands 1mm proud."""
    spec = hole.clearance(M6, d=6.6 * mm, cbore=(10.8 * mm, 5 * mm))
    assert spec.seat == "counterbore" and spec.seat_length == 5 * mm and spec.bore_d == 6.6 * mm
    assert [s.d for s in spec.segments] == [10.8 * mm, 6.6 * mm] and spec.recess.value == pytest.approx(-1.0)
    assert str(spec) == "hole.clearance(M6, d=6.6*mm, cbore=(10.8*mm, 5*mm))"
    assert [c.kind for c in spec.checks] == ["under seat"]


@pytest.mark.parametrize("call, words", [
    (lambda: hole.clearance(M5, d=5 * mm), "a 5mm hole does not pass M5 (5mm): name the screw it takes"),
    (lambda: hole.clearance(M4, "loose", d=5 * mm), "takes no fit: drop fit="),
    (lambda: hole.clearance(M6, d=6.6 * mm, cbore=(10.8 * mm, 5 * mm), recess=1 * mm), "takes no recess="),
    (lambda: hole.clearance(M6, d=6.6 * mm, cbore=(9 * mm, 5 * mm)), "wider than M6's head (10mm)"),
    (lambda: hole.clearance(M4, d=5 * mm, seat="counterbore"), "cbore=(<its diameter>, <its depth>)"),
    (lambda: hole.clearance(M6, d=6.6 * mm, cbore=10.8 * mm), "(diameter, depth), two lengths"),
])
def test_a_stated_hole_refuses_what_does_not_fit(call, words):
    with pytest.raises(HoleError) as exc:
        call()
    assert exc.value.code == "bad-hole" and words in exc.value.message, exc.value.message


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(80 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        h = data.NEMA23.bolts.value / 2
        self.taps = Holes(hole.tapped(M4), 10 * mm, at=[xyz(x=x * mm, y=y * mm) for x, y in
                                                        ((-h, -h), (h, -h), (h, h), (-h, h))]).through(self.slab.top)
        self.seat = Datum.frame(normal="+z")
        self.port("seat", self.seat)


class Motor(Assembly):
    """A NEMA 23 face down on a plate: its M4 bolts through its Ø5.0 flange holes into the plate's taps."""

    screw = M4

    def build(self):
        self.plate = Plate()
        self.motor = Nema(23).at(0 * mm, 0 * mm, 5 * mm, axis="-z")

    def checks(self):
        yield screw_fits(self.screw, 16 * mm, through=self.motor.screw_holes, into=self.plate.taps)  # 5 flange + 5 gap
        yield reach(self.motor.screw_holes)


def test_the_nema_23s_holes_take_an_m4_through_and_are_reached():
    """R1 §7.1: Novanta's Ø5.0 for M4: screw_fits passes it and reach reads it (the probe's 12 unchecked screws)."""
    result = build(Motor())
    assert result.ok and all(c.passed for c in result.checks), [c.message for c in result.checks]
    assert data.NEMA23.screw is M4 and "M4" in str(data.NEMA23.extra())


def test_an_m5_does_not_pass_the_nema_23s_hole():
    with pytest.raises(ModelError) as exc:
        screw_fits(M5, 12 * mm, through=Nema(23).record().screw_holes, into=Plate().record().taps)
    assert exc.value.code == "bad-check-args"
    assert "M5 (5mm) does not pass through" in exc.value.message and "the maker's 5mm hole for M4" in \
        exc.value.message, exc.value.message


@pytest.mark.parametrize("part, holes, screw", [
    (lambda: Nema(23), "screw_holes", M4),
    (lambda: FlangeNut("T8"), "holes", M3),
    (lambda: PillowBlock("KFL08"), "holes", M4),
    (lambda: PillowBlock("KP08"), "holes", M4),
    (lambda: BearingBlock("SC8UU"), "through_holes", M3),
    (lambda: BearingBlock("SC10UU"), "through_holes", M4),
    (lambda: ShaftSupport("SK8"), "holes", M5),
    (lambda: Board("arduino_uno"), "mounting_holes", M3),
    (lambda: Foot("720"), "hole", M3),
    (lambda: Rail("MGN12", 100 * mm), "holes", M3),
])
def test_every_bought_parts_holes_name_their_screw(part, holes, screw):
    """R1 §1: each spec's holes from its own `screw`; screw_fits and reach take them."""
    p = part().record()
    h = getattr(p, holes)
    assert h.spec is not None and h.spec.purpose == "clearance" and h.spec.item is screw, h.spec
    assert screw_fits(screw, 30 * mm, through=h, into=Plate().record().taps if screw is M4 else
                      _tapped(screw)) is not None
    assert reach(h) is not None


def _tapped(screw):
    class Taps(Part):
        def build(self):
            self.slab = Box(20 * mm, 20 * mm, 10 * mm)
            self.taps = Holes(hole.tapped(screw), 8 * mm).through(self.slab.top)

    return Taps().record().taps


def test_the_flange_nut_draws_its_own_holes():
    """R1 §1: the T8's Ø3.5 for M3 from its data (the probe's SFU nut was drawn M3 whatever hole_d said)."""
    t8 = FlangeNut("T8").record()
    assert t8.holes.spec.bore_d == 3.5 * mm and t8.holes.spec.item is M3
    mine = dataclasses.replace(data.T8, name="MY_NUT", hole_d=4.5 * mm, pcd=32 * mm, holes=6, screw=M4)
    own = FlangeNut(spec=mine).record()
    assert own.holes.spec.bore_d == 4.5 * mm and own.holes.spec.item is M4 and len(own.holes.at) == 6
    assert own.screws.hardware is M4


def test_a_spec_naming_no_screw_is_refused_naming_the_field():
    """R1 §1: a custom spec (the user's own BK block) declares its screw; a refusal names the field to add."""
    mine = dataclasses.replace(data.KP08, name="MY_BK", screw=None)
    holes = PillowBlock(spec=mine).record().holes
    with pytest.raises(ModelError) as exc:
        screw_fits(M5, 20 * mm, through=holes, into=_tapped(M5))
    assert "its spec names no screw: give it one, PillowBlockSpec(..., screw=M4)" in exc.value.message, \
        exc.value.message
    with pytest.raises(ModelError) as exc:
        reach(holes)
    assert "PillowBlockSpec(..., screw=M4)" in exc.value.message, exc.value.message


def test_any_screw_thinner_than_a_stated_hole_passes_and_a_thicker_one_is_named():
    """R1 §1: screw_fits takes any screw whose major diameter passes a stated hole: an M2.5 in the MGN12 rail's Ø3.5;
    a #6-32 (3.505mm) is 5µm too thick."""
    rail = Rail("MGN12", 100 * mm).record().holes
    assert screw_fits(M2_5, 10 * mm, through=rail, into=_tapped(M2_5)) is not None
    with pytest.raises(ModelError) as exc:
        screw_fits(UNC6_32, 10 * mm, through=rail, into=_tapped(UNC6_32))
    assert "6-32 (3.5052mm) does not pass through rail.holes, the maker's 3.5mm hole for M3" in exc.value.message
```

- [ ] **Step 2: Run them, see them fail.**

Run: `uv run pytest tests/holes/test_r1_bought_holes.py -q`
Expected: FAIL (`clearance() got an unexpected keyword argument 'd'`).

- [ ] **Step 3: Implement.** Apply this change (every hunk is Task 1's; the Source texts are the research's):

```diff
--- a/src/aicad/hole/make.py
+++ b/src/aicad/hole/make.py
@@ -89,14 +89,82 @@
     return f"{q.value:g}*mm"
 
 
-def clearance(screw: Bolt, fit: str = "normal", seat: str | None = None, recess: Quantity | None = None) -> HoleSpec:
+MAKER_HOLE = ("the maker's own hole: its drawing's diameter (and counterbore), not an ISO 273 fit; "
+              "screw_fits passes any screw thinner than it")
+
+
+def _stated(bolt: Bolt, fit, seat, recess, d, cbore, source) -> HoleSpec:
+    """`hole.clearance(screw, d=, cbore=)` (R1 spec §1): a maker's hole of a stated diameter `d` (default the
+    screw's ISO 273 normal bore, when only `cbore` is stated) and, with `cbore=(diameter, depth)`, a counterbore of
+    its own size for a socket head. Its `fit` is "stated"."""
+    who = _name(bolt)
+    if fit != "normal":
+        raise HoleError(f"hole.clearance d= is the maker's own diameter, so it takes no fit: drop fit= "
+                        f"(hole.clearance({who}, d=...))", source=source)
+    if recess is not None:
+        raise HoleError("hole.clearance cbore= states the counterbore's own depth, so it takes no recess=: drop "
+                        "recess", source=source)
+    if d is None:
+        table = clearance_table(bolt)
+        if table is None or "normal" not in table:
+            raise CatalogError(f"hole.clearance: no ISO 273 data for {who}: state its hole, "
+                               f"hole.clearance({who}, d=..., cbore=...)", source=source)
+        d = table["normal"]
+    d = require(d, "length", "hole.clearance d", source)
+    if not d.value > bolt.d.value:
+        raise HoleError(f"hole.clearance({who}, d={_py(d)}): a {mm_text(d.value)} hole does not pass {who} "
+                        f"({mm_text(bolt.d.value)}): name the screw it takes, a thinner one", source=source)
+    bore = Segment("circle", d, None, label=f"bore ({who}, the maker's)", note="the maker's drawing")
+    sources, checks = [MAKER_HOLE], ()
+    if cbore is None:
+        if seat is not None:
+            raise HoleError(f"hole.clearance d= with seat={value_text(seat)}: a maker's counterbore is stated, "
+                            f"cbore=(<its diameter>, <its depth>)", source=source)
+        segments, depth = (bore,), None
+    else:
+        if seat not in (None, "counterbore"):
+            raise HoleError(f"hole.clearance cbore= is a counterbore, for a socket head: seat={value_text(seat)} "
+                            f"does not take one", source=source)
+        if bolt.head != "socket":
+            raise HoleError(f"{who} is a flat head: a counterbore (cbore=) seats a socket head, "
+                            f"{_twin(bolt, 'socket')}", source=source)
+        if not (isinstance(cbore, (tuple, list)) and len(cbore) == 2):
+            raise HoleError(f"hole.clearance cbore= is (diameter, depth), two lengths, got {value_text(cbore)}",
+                            source=source)
+        cb_d = require(cbore[0], "length", "hole.clearance cbore diameter", source)
+        depth = require(cbore[1], "length", "hole.clearance cbore depth", source)
+        if not cb_d.value > max(d.value, bolt.head_d.value):
+            raise HoleError(f"hole.clearance cbore=({_py(cb_d)}, ...): the counterbore must be wider than {who}'s "
+                            f"head ({mm_text(bolt.head_d.value)}) and the bore", source=source)
+        if not depth.value > 0:
+            raise HoleError(f"hole.clearance cbore depth must be positive, got {depth}", source=source)
+        segments = (Segment("circle", cb_d, depth, role="seat", label=f"counterbore ({who}, the maker's, "
+                            f"{mm_text(depth.value)} deep)", note="the maker's drawing"), bore)
+        checks = (CheckSpec("under seat", why="the profile's min_wall"),)
+        seat = "counterbore"
+    sources.append(FDM_HOLE)
+    call = (f"hole.clearance({who}, d={_py(d)}" + (f", cbore=({_py(cbore[0])}, {_py(cbore[1])})" if cbore else "")
+            + ")")
+    recess = None if cbore is None else Quantity(depth.value - bolt.head_h.value, "length")
+    return HoleSpec("clearance", bolt, "stated", segments, checks=checks, sources=tuple(sources), seat=seat,
+                    recess=recess, call=call)
+
+
+def clearance(screw: Bolt, fit: str = "normal", seat: str | None = None, recess: Quantity | None = None, *,
+              d: Quantity | None = None, cbore: tuple | None = None) -> HoleSpec:
     """A hole a screw passes through (M6a spec §1): ISO 273's bore for `fit` (close|fine|H12,
     normal|medium|free|H13, loose|coarse|H14) and, with `seat="counterbore"` (a socket head), DIN 974-1's
     counterbore `head_h + recess` deep, or with `seat="countersink"` (a flat head), a cone of the head's own angle
     whose mouth is the head widened by 2·recess·tan(angle/2), so the head sits `recess` below the surface. Checks:
-    `under seat`, the material left under a seat. `recess` (default 0.2mm) needs a seat."""
+    `under seat`, the material left under a seat. `recess` (default 0.2mm) needs a seat.
+
+    R1: `d=` states a maker's diameter (a NEMA 23's Ø5.0, `hole.clearance(M4, d=5*mm)`), and `cbore=(diameter,
+    depth)` its counterbore (a BK10's Ø6.6 under Ø10.8 x 5, `hole.clearance(M6, d=6.6*mm, cbore=(10.8*mm, 5*mm))`):
+    the hole is still for that screw, so `screw_fits` (any screw thinner than `d`) and `reach` read it."""
     source = caller_source()
     bolt = _bolt(screw, "hole.clearance", source)
+    if d is not None or cbore is not None:
+        return _stated(bolt, fit, seat, recess, d, cbore, source)
     key = fit.lower() if isinstance(fit, str) else None
     if key not in FIT_ALIASES:
         raise CatalogError(f"hole.clearance: unknown fit {value_text(fit)} (fits: close|fine|H12, "

--- a/src/aicad/checks.py
+++ b/src/aicad/checks.py
@@ -596,7 +596,13 @@
                              code="bad-check-args", source=source)
         item = holes.spec.item
         bolt = item.bolt if holes.spec.purpose == "insert" else item
-        if bolt.d != screw.d:
+        if holes.spec.fit == "stated":  # R1: a maker's hole of a stated diameter passes any screw thinner than it
+            if not screw.d.value < holes.spec.bore_d.value:
+                raise ModelError(f"screw_fits: {screw.name} ({value_text(screw.d)}) does not pass through "
+                                 f"{holes.path}, the maker's {value_text(holes.spec.bore_d)} hole for {bolt.name}: "
+                                 f"{bolt.name}, or another screw thinner than {value_text(holes.spec.bore_d)}",
+                                 code="bad-check-args", source=source)
+        elif bolt.d != screw.d:
             raise ModelError(f"screw_fits: the {what} hole is for {bolt.name}, not {screw.name}",
                              code="bad-check-args", source=source)
         if what == "through" and holes.spec.seat is not None and bolt.head != screw.head:
@@ -631,7 +637,7 @@
 
     if isinstance(value, Holes):
         made = str(value.spec) if value.spec is not None else f"Holes({value_text(2 * value.r * mm)}), no hole spec"
-        return f"{value.path} ({made})"
+        return f"{value.path} ({made}){screw_field_hint(value)}"
     if isinstance(value, Port):
         ref = value.ref
         if isinstance(ref, Holes) and ref.owner is value.owner:
@@ -640,6 +646,21 @@
         return (f"port {value} (a {value.kind} port; screw_fits takes the Holes itself, a direct child's feature "
                 f"like self.base.inserts)")
     return value_text(value)
+
+
+def screw_field_hint(holes) -> str:
+    """R1: a bare `Holes` of a bought part whose spec has a `screw` field left None (a spec of your own): the field
+    to add, `"; its spec names no screw: give it one, PillowBlockSpec(..., screw=M4)"`; else ""."""
+    import dataclasses
+
+    if holes.spec is not None:
+        return ""
+    spec = getattr(holes.owner, "spec", None)
+    if not dataclasses.is_dataclass(spec) or "screw" not in {f.name for f in dataclasses.fields(spec)}:
+        return ""
+    if spec.screw is not None:
+        return ""
+    return f"; its spec names no screw: give it one, {type(spec).__name__}(..., screw=M4)"
 
 
 def _other_thread(item, screw) -> bool:

--- a/src/aicad/access.py
+++ b/src/aicad/access.py
@@ -277,8 +277,10 @@
                     and screw_of(t.spec) is not None)
         ok_port = isinstance(t, Port) and t.kind in ("frame", "datum") and isinstance(t.hardware, (Bolt, WoodScrew))
         if not (ok_holes or ok_port):
+            from aicad.checks import screw_field_hint
+
             held = (f": {t.path} ({t.spec if t.spec is not None else 'a bare diameter'}) holds no screw"
-                    if isinstance(t, Holes) else "")
+                    f"{screw_field_hint(t)}" if isinstance(t, Holes) else "")
             raise _bad(f"reach takes a Holes a screw is driven through or into (hole.clearance, hole.pilot, "
                        f"hole.insert, hole.tapped, hole.nut_trap) of a direct child, a hole-pattern port of one (a "
                        f"servo's tabs), or a frame port whose hardware is a screw (a coupler's set_a, a pulley's "

--- a/src/aicad/parts/data.py
+++ b/src/aicad/parts/data.py
@@ -91,6 +91,15 @@
 FLANGE_23_TYPICAL = Source("a NEMA 23's flange", "5mm thick, its through holes in it", "typical",
                            note="MOONS' p. 43 drawing read gives no flange thickness; 57mm steppers' flanges are about "
                                 "5mm: check your part")
+SCREW_FOR_HOLE = Source("the screw a maker's hole takes", "the metric screw whose ISO 273 clearances (close to "
+                        "loose) bracket the hole", "typical",
+                        note="assumed: the drawings give the hole, not the screw (R1: aicad names the screw so "
+                             "screw_fits and reach can read the hole)")
+NEMA23_SCREW = Source("the screw a NEMA 23's flange holes take", "M4: the Ø5.0 +/-0.25 holes (Novanta) clear it at any "
+                      "tolerance; #10 (4.83mm) only near nominal; M5 (5.0mm) not", "typical",
+                      url="https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2026/01/"
+                          "Nema23_motors_2022.pdf",
+                      note="R1 research: the hole equals M5's nominal diameter rather than clearing it")
 HAND_TYPICAL = Source("the hand turning a key or a driver", "a Ø20 x 20mm zone beyond its shaft", "typical",
                       note="the D1 spec's Ø20mm; no source on tool-swing room: the reach check is conservative")
 
@@ -169,6 +178,11 @@
 
     def __repr__(self) -> str:
         return f"{type(self).__name__}({self.name})"
+
+
+def _screw_extra(screw, source: Source = SCREW_FOR_HOLE) -> dict:
+    """The catalog's line for the screw a part's holes take (R1), its source named; nothing when it names none."""
+    return {} if screw is None else {"screw": f"{screw.name} ({source.where})"}
 
 
 def _refuse(what: str, given, have: str, own: str):
@@ -300,7 +314,7 @@
                         card.SHAFT_L_17, card.FLAT_L_17, card.FLAT_17, face.tapped, None, M3, CONNECTOR,
                         torque=torque)
     return NemaSpec(23, chosen, lengths, face.flange, face.bolts, face.pilot, face.pilot_h, face.shaft,
-                    card.SHAFT_L_23, card.FLAT_L_23, card.FLAT_23, None, face.flange_hole, M5, CONNECTOR,
+                    card.SHAFT_L_23, card.FLAT_L_23, card.FLAT_23, None, face.flange_hole, face.screw, CONNECTOR,
                     sourced(5 * mm, FLANGE_23_TYPICAL), torque=torque)
 
 
@@ -429,6 +443,7 @@
     hole_d: Quantity
     pcd: Quantity
     holes: int = 4
+    screw: Bolt | None = None  # R1: the screw its holes take (None: a spec of your own that names none)
     source: str = field(default="", compare=False)
 
     @property
@@ -436,7 +451,7 @@
         return f'FlangeNut("{self.name}")'
 
     def extra(self) -> dict:
-        return {"holes": self.holes}
+        return {"holes": self.holes, **_screw_extra(self.screw)}
 
     def pattern(self) -> list[tuple[Quantity, Quantity]]:
         """The holes' centres about the nut's axis, from 45deg counter-clockwise, for `Holes(at=)`."""
@@ -445,7 +460,7 @@
                 for a in (math.radians(45 + 360 * k / self.holes) for k in range(self.holes))]
 
 
-T8 = FlangeNutSpec("T8", *_s((8, 22, 3.5, 15, 10, 3.5, 16), T8_VENDORS))
+T8 = FlangeNutSpec("T8", *_s((8, 22, 3.5, 15, 10, 3.5, 16), T8_VENDORS), screw=M3)
 FLANGE_NUTS = {"T8": T8}
 
 
@@ -551,16 +566,20 @@
     thickness: Quantity
     hole_d: Quantity
     block_w: Quantity
+    screw: Bolt | None = None  # R1: the screw its holes take
     source: str = field(default="", compare=False)
 
     @property
     def part(self) -> str:
         return f'ShaftSupport("{self.name}")'
+
+    def extra(self) -> dict:
+        return _screw_extra(self.screw)
 
 
 _SH = {"SK8": (8, 20, 42, 32.8, 6, 32, 14, 5.5, 21), "SK10": (10, 20, 42, 32.8, 6, 32, 14, 5.5, 21),
        "SK12": (12, 23, 42, 37.5, 6, 32, 14, 5.5, 21)}
-SHAFT_SUPPORTS = {n: ShaftSupportSpec(n, *_s(v, MYT_SH)) for n, v in _SH.items()}
+SHAFT_SUPPORTS = {n: ShaftSupportSpec(n, *_s(v, MYT_SH), screw=M5) for n, v in _SH.items()}
 SK8, SK10, SK12 = SHAFT_SUPPORTS.values()
 
 
@@ -588,6 +607,7 @@
     tap_depth: Quantity
     hole_d: Quantity
     tap: Bolt = M4
+    screw: Bolt | None = None  # R1: the screw its `hole_d` through holes take, from below
     source: str = field(default="", compare=False)
 
     @property
@@ -599,12 +619,13 @@
         return ("bearing block", "linear bearing block", "pillow linear", "scs", "sc", "scs" + self.name[2:].lower())
 
     def extra(self) -> dict:
-        return {"tap": self.tap.name}
-
-
-_SC = {"SC8UU": ((8, 11, 34, 22, 24, 18, 30, 8, 3.4), M4), "SC10UU": ((10, 13, 40, 26, 28, 21, 35, 12, 4.3), M5),
-       "SC12UU": ((12, 15, 42, 28, 30.5, 26, 36, 12, 4.3), M5)}
-BEARING_BLOCKS = {n: BearingBlockSpec(n, *_s(v, MYT_SC), tap) for n, (v, tap) in _SC.items()}
+        return {"tap": self.tap.name, **_screw_extra(self.screw)}
+
+
+_SC = {"SC8UU": ((8, 11, 34, 22, 24, 18, 30, 8, 3.4), M4, M3),
+       "SC10UU": ((10, 13, 40, 26, 28, 21, 35, 12, 4.3), M5, M4),
+       "SC12UU": ((12, 15, 42, 28, 30.5, 26, 36, 12, 4.3), M5, M4)}
+BEARING_BLOCKS = {n: BearingBlockSpec(n, *_s(v, MYT_SC), tap, screw) for n, (v, tap, screw) in _SC.items()}
 SC8UU, SC10UU, SC12UU = BEARING_BLOCKS.values()
 
 
@@ -804,11 +825,15 @@
     hole_pitch: Quantity
     axis_h: Quantity | None = None
     style: str = "flange"
+    screw: Bolt | None = None  # R1: the screw its holes take (None: a spec of your own that names none)
     source: str = field(default="", compare=False)
 
     @property
     def part(self) -> str:
         return f'PillowBlock("{self.name}")'
+
+    def extra(self) -> dict:
+        return _screw_extra(self.screw)
 
 
 def _span(v: float, lo: float, hi: float, source: Source) -> Sourced:
@@ -816,9 +841,9 @@
 
 
 KFL08 = PillowBlockSpec("KFL08", *_s((8,), KFL_VENDORS), _span(48, 47, 48, KFL_VENDORS), *_s((27, 11), KFL_VENDORS),
-                        _span(5, 4.8, 5, KFL_VENDORS), _span(36.5, 36, 37, KFL_VENDORS))
+                        _span(5, 4.8, 5, KFL_VENDORS), _span(36.5, 36, 37, KFL_VENDORS), screw=M4)
 KP08 = PillowBlockSpec("KP08", *_s((8, 55, 13, 29), KP_VENDORS), _span(5, 4.8, 5, KP_VENDORS),
-                       *_s((42, 15), KP_VENDORS), style="pillow")
+                       *_s((42, 15), KP_VENDORS), style="pillow", screw=M4)
 PILLOW_BLOCKS = {"KFL08": KFL08, "KP08": KP08}
 
 

--- a/src/aicad/parts/drive_data.py
+++ b/src/aicad/parts/drive_data.py
@@ -685,11 +685,15 @@
     parts_h: Quantity
     holes: tuple = field(default=(), compare=False)
     own_words: tuple = field(default=(), compare=False)
+    screw: Bolt | None = M3  # R1: the screw its holes take (None: a spec of your own that names none)
     source: str = field(default="", compare=False)
 
     @property
     def words(self) -> tuple[str, ...]:
         return self.own_words
+
+    def extra(self) -> dict:
+        return {} if self.screw is None else {"screw": self.screw.name}
 
     @property
     def part(self) -> str:

--- a/src/aicad/parts/screws.py
+++ b/src/aicad/parts/screws.py
@@ -1,6 +1,5 @@
 """Lead screws and their nuts (D1 spec §1): `LeadScrew` (a plain rod, its thread cosmetic: designation, lead and
 length) and `FlangeNut` (vendor-typical T8). Pure Python."""
-from aicad.catalog import M3
 from aicad.core.datums import Datum
 from aicad.core.features import Cylinder, Holes
 from aicad.core.part import Part
@@ -46,7 +45,7 @@
     """A lead screw's flange nut (`FlangeNut("T8")`, vendor-typical): the flange's body-side face at z = 0, the
     flange below it, the body rising from it, the thread's bore through. Ports `flange` (that face, n +z: put it
     under the carriage, `joint(self.carriage.nut_seat, self.nut.flange)`, so the carriage's weight bears on it) and
-    `screws` (its four holes, drawn as ISO 273's loose M3, Ø3.6, for the vendors' Ø3.5, so
+    `screws` (its holes, the spec's `hole_d` for its `screw` (R1: `hole.clearance(M3, d=3.5*mm)` on a T8), so
     `screw_fits(through=nut.holes)` reads them)."""
 
     process = "none"
@@ -64,8 +63,10 @@
         self.flange_disc = Cylinder(_plain(s.flange_d) / 2, t).at(0 * mm, 0 * mm, -t)
         self.body = Cylinder(_plain(s.body_d) / 2, _plain(s.length) - t).on(self.flange_disc.top)
         self.bore = Holes(_plain(s.thread_d)).through(self.body.top)
-        self.holes = Holes(clearance(M3, "loose"), at=s.pattern()).through(self.flange_disc.bottom)
+        # R1: the spec's own holes for its own screw (the T8's Ø3.5 for M3), never a fixed M3
+        made = clearance(s.screw, d=_plain(s.hole_d)) if s.screw is not None else _plain(s.hole_d)
+        self.holes = Holes(made, at=s.pattern()).through(self.flange_disc.bottom)
         self.flange_frame = Datum.frame(normal="+z")
         self.port("flange", self.flange_frame, hardware=s)
-        self.port("screws", self.holes, hardware=M3)
+        self.port("screws", self.holes, **({"hardware": s.screw} if s.screw is not None else {}))
 

--- a/src/aicad/parts/linear.py
+++ b/src/aicad/parts/linear.py
@@ -1,5 +1,4 @@
 """Rods, linear bearings, their supports and housings, miniature rails and their carriages (D1 spec §1). Pure."""
-from aicad.catalog import M3, M5
 from aicad.core.datums import Datum
 from aicad.core.features import Box, Cylinder, Extrude, Holes
 from aicad.core.part import Part
@@ -65,7 +64,8 @@
 
 class ShaftSupport(Part):
     """A rod's end support (`ShaftSupport("SK8")`): its base on z = 0 (W along x, B along y), an upright block, the
-    rod's bore along +y at z = axis_h. Ports `base` (n −z), `axis` (n +y), `screws` (two Ø5.5 holes: M5)."""
+    rod's bore along +y at z = axis_h. Ports `base` (n −z), `axis` (n +y), `screws` (two Ø5.5 holes for its spec's
+    `screw`, M5)."""
 
     process = "none"
     material = "aluminium_6061"
@@ -83,19 +83,20 @@
         self.axis_frame = Datum.frame(at=(0 * mm, -_plain(s.thickness) / 2, _plain(s.axis_h)), normal="+y")
         self.rod_bore = Holes(_plain(s.shaft), at=[xyz(x=0 * mm, z=_plain(s.axis_h))]).through(self.block.front)
         half = _plain(s.hole_pitch) / 2
-        self.holes = Holes(clearance(M5), at=[xyz(x=-half, y=0 * mm), xyz(x=half, y=0 * mm)]).through(
+        made = clearance(s.screw, d=_plain(s.hole_d)) if s.screw is not None else _plain(s.hole_d)
+        self.holes = Holes(made, at=[xyz(x=-half, y=0 * mm), xyz(x=half, y=0 * mm)]).through(
             self.base_plate.bottom)
         self.port("base", self.base_plate.bottom, hardware=s)
         self.port("axis", self.axis_frame)
-        self.port("screws", self.holes, hardware=M5)
+        self.port("screws", self.holes, **({"hardware": s.screw} if s.screw is not None else {}))
 
 
 class BearingBlock(Part):
     """A linear bearing's housing (`BearingBlock("SC8UU")`): its base on z = 0 (`width` along x, `length` along y),
     the rod's bore along +y at z = axis_h. Ports `base` (n −z), `top` (n +z), `axis` (a frame on the axis at its
     front face, n +y), `screws` (the four taps in its top, the Holes `taps`: `screw_fits(M4, 8*mm, through=plate.holes,
-    into=block.taps)`), `through` (the same four as MYT's `hole_d` holes through the block, Ø3.4: an M3 from below,
-    hardware M3)."""
+    into=block.taps)`), `through` (the same four as MYT's `hole_d` holes through the block for its spec's `screw`: an
+    SC8UU's Ø3.4 takes an M3 from below, an SC10UU's Ø4.3 an M4)."""
 
     process = "none"
     material = "aluminium_6061"
@@ -114,22 +115,24 @@
         self.taps = Holes(tapped(s.tap), _plain(s.tap_depth),
                           at=[xyz(x=x, y=y) for x, y in ((-u, -v), (u, -v), (u, v), (-u, v))]).through(self.body.top)
         # the taps' drill goes on through the block (MYT's through holes), so an M3 bolts it down from below
-        self.through_holes = Holes(_plain(s.hole_d),
-                                   at=[xyz(x=x, y=y) for x, y in ((-u, -v), (u, -v), (u, v), (-u, v))]).through(
-            self.body.bottom)
+        made = clearance(s.screw, d=_plain(s.hole_d)) if s.screw is not None else _plain(s.hole_d)
+        # the whole block's height: a spec hole would stop where it first comes out (into a tap's drill)
+        self.through_holes = Holes(made, _plain(s.height),
+                                   at=[xyz(x=x, y=y) for x, y in ((-u, -v), (u, -v), (u, v), (-u, v))]
+                                   ).through(self.body.bottom)
         self.axis_frame = Datum.frame(at=(0 * mm, -_plain(s.length) / 2, _plain(s.axis_h)), normal="+y")
         self.port("base", self.body.bottom, hardware=s)
         self.port("top", self.body.top)
         self.port("axis", self.axis_frame)
         self.port("screws", self.taps, hardware=s.tap)
-        self.port("through", self.through_holes, hardware=M3)
+        self.port("through", self.through_holes, **({"hardware": s.screw} if s.screw is not None else {}))
 
 
 class Rail(Part):
     """A miniature linear rail (`Rail("MGN12", length=200*mm)`): along +x from x = 0 to `length`, centred on y = 0,
     its base on z = 0. Ports `base` (n −z), `top` (n +z: a carriage's seat), `screws` (its counterbored holes, at
-    `pitch` and centred: `spec.holes(length)`; drawn as ISO 273's loose M3, Ø3.6, for HIWIN's Ø3.5, so
-    `screw_fits(through=rail.holes)` reads them, under HIWIN's Ø6.0 x 4.5 counterbore)."""
+    `pitch` and centred: `spec.holes(length)`; HIWIN's own Ø3.5 under its Ø6.0 x 4.5 counterbore for the rail table's
+    M3, `hole.clearance(M3, d=3.5*mm, cbore=(6*mm, 4.5*mm))` (R1), so `screw_fits(through=rail.holes)` reads them)."""
 
     process = "none"
     material = "steel"
@@ -147,10 +150,9 @@
         s = self.spec
         L = self.length
         self.body = Box(L, _plain(s.width), _plain(s.height)).at(L / 2, 0 * mm, 0 * mm)
-        # the counterbore is the screw's head + recess deep: MGN12's 4.5mm is M3's 3mm head + 1.5, MGN9's 3.5 + 0.5
-        recess = _plain(s.cbore_h) - s.screw.head_h
-        self.holes = Holes(clearance(s.screw, "loose", seat="counterbore", recess=recess),
-                           at=[xyz(x=x, y=0 * mm) for x in s.holes(L)]).through(self.body.top)
+        # R1: HIWIN's own hole and counterbore (MGN12: Ø3.5 under Ø6.0 x 4.5) for the rail table's screw
+        made = clearance(s.screw, d=_plain(s.hole_d), cbore=(_plain(s.cbore_d), _plain(s.cbore_h)))
+        self.holes = Holes(made, at=[xyz(x=x, y=0 * mm) for x in s.holes(L)]).through(self.body.top)
         self.port("base", self.body.bottom, hardware=s)
         self.port("top", self.body.top)
         self.port("screws", self.holes, hardware=s.screw)

--- a/src/aicad/parts/rotary.py
+++ b/src/aicad/parts/rotary.py
@@ -1,6 +1,6 @@
 """Ball bearings and housed bearings (D1 spec §1): `BallBearing` (NSK's miniature bearings, open or flanged) and
 `PillowBlock` (vendor-typical KFL08 and KP08). Pure Python."""
-from aicad.catalog import M4
+from aicad.hole import clearance
 from aicad.core.datums import Datum
 from aicad.core.features import Box, Cylinder, Holes
 from aicad.core.part import Part
@@ -42,8 +42,9 @@
     (y) plate `height` thick, its bore along +z through, two holes ±hole_pitch/2 on x; `axis` a frame on the bore's
     axis at the base, n +z. A pillow block (KP): `length` (x) x `width` (y, along the shaft) x `height`, its bore along
     +y at z = axis_h, two holes ±hole_pitch/2 on x through its foot; `axis` a frame on the axis at its front face,
-    n +y. Ports `base` (n −z), `axis`, `screws` (the two holes, M4: the vendors' Ø4.8 to 5 holes are ISO 273's
-    loose M4, 4.8, and pass no M5; the vendors' listings name no screw)."""
+    n +y. Ports `base` (n −z), `axis`, `screws` (the two holes for its spec's `screw`, M4 (R1: `hole.clearance(M4,
+    d=5*mm)`): the vendors' Ø4.8 to 5 holes are ISO 273's loose M4, 4.8, and pass no M5; the listings name no
+    screw); a spec of your own with no `screw` draws them bare, and screw_fits names the field."""
 
     process = "none"
     material = "steel"
@@ -59,8 +60,8 @@
         W = _plain(s.width)
         self.body = Box(_plain(s.length), W, _plain(s.height))
         half = _plain(s.hole_pitch) / 2
-        self.holes = Holes(_plain(s.hole_d), at=[xyz(x=-half, y=0 * mm), xyz(x=half, y=0 * mm)]).through(
-            self.body.bottom)
+        made = clearance(s.screw, d=_plain(s.hole_d)) if s.screw is not None else _plain(s.hole_d)
+        self.holes = Holes(made, at=[xyz(x=-half, y=0 * mm), xyz(x=half, y=0 * mm)]).through(self.body.bottom)
         if s.style == "pillow":
             h = _plain(s.axis_h)
             self.bore = Holes(_plain(s.bore), at=[xyz(x=0 * mm, z=h)]).through(self.body.front)
@@ -70,5 +71,5 @@
             self.axis_frame = Datum.frame(normal="+z")
         self.port("base", self.body.bottom, hardware=s)
         self.port("axis", self.axis_frame)
-        self.port("screws", self.holes, hardware=M4)
+        self.port("screws", self.holes, **({"hardware": s.screw} if s.screw is not None else {}))
 

--- a/src/aicad/parts/boards.py
+++ b/src/aicad/parts/boards.py
@@ -1,7 +1,6 @@
 """Feet and controller boards (G2b spec §1): `Foot` (3M Bumpon self-adhesive, Keystone screw-on) and `Board` (an
 Arduino Uno with a CNC shield, the EiBotBoard, BTT SKR Mini E3 V3, MKS DLC32), each with its sourced outline and
 holes. Pure Python."""
-from aicad.catalog import M3
 from aicad.core.datums import Datum
 from aicad.core.features import Box, Cylinder, Holes
 from aicad.core.part import Part
@@ -40,9 +39,9 @@
             self.body = Cylinder(d / 2, h).at(0 * mm, 0 * mm, -h)
         self.base_frame = Datum.frame(normal="+z")
         self.port("base", self.base_frame, hardware=s)
-        if s.family == "screw":
-            self.hole = Holes(_plain(s.hole_d)).through(self.body.top)
-            self.counterbore = Holes(_plain(s.cb_d), _plain(s.cb_depth)).through(self.body.bottom)
+        if s.family == "screw":  # R1: its hole for its screw, the head in its counterbore from below
+            self.hole = Holes(clearance(s.screw, d=_plain(s.hole_d), cbore=(_plain(s.cb_d), _plain(s.cb_depth)))
+                              ).through(self.body.bottom)
             self.screw_frame = Datum.frame(at=(0 * mm, 0 * mm, -h + _plain(s.cb_depth)), normal="-z")
             self.port("screw", self.screw_frame, hardware=s.screw)
 
@@ -74,11 +73,14 @@
         points = [xyz(x=u, y=v) for u, v in s.pattern()]
         self.slab = Box(_plain(s.length), _plain(s.width), t)
         # from the top, before the components envelope covers it: the screws go down into standoffs
-        self.mounting_holes = Holes(clearance(M3, "close"), at=points).through(self.slab.top)
+        # R1: the board's own drawn hole (the Uno's Ø3.2, the EBB's Ø3.302) for its spec's screw
+        made = clearance(s.screw, d=_plain(s.hole_d)) if s.screw is not None else _plain(s.hole_d)
+        self.mounting_holes = Holes(made, at=points).through(self.slab.top)
         self.parts = Box(_plain(s.length), _plain(s.width), _plain(s.parts_h)).at(0 * mm, 0 * mm, t)
         self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, t), normal="+z")
         self.wells = Holes(WELL, _plain(s.parts_h), at=points).through(self.parts.top)
-        self.port("mounting", self.mounting_holes, face=self.slab.bottom, hardware=M3)
+        self.port("mounting", self.mounting_holes, face=self.slab.bottom,
+                  **({"hardware": s.screw} if s.screw is not None else {}))
         self.port("top", self.top_frame)
         self.port("bottom", self.slab.bottom, load="up")
 

--- a/src/aicad/parts/motors.py
+++ b/src/aicad/parts/motors.py
@@ -7,7 +7,7 @@
 from aicad.core.part import Part
 from aicad.core.sketch import Sketch
 from aicad.core.units import mm
-from aicad.hole import tapped
+from aicad.hole import clearance, tapped
 from aicad.parts.data import CouplerSpec, NemaSpec, _plain, coupler, nema, set_screw
 
 # How far a NEMA 23's body stands back from each flange hole's axis behind the flange: an M5 washer's Ø10 (typical,
@@ -24,7 +24,8 @@
     shaft), `shaft_tip`, `screws` (the tapped holes, the Holes `screw_holes`: `screw_fits(M3, 8*mm, through=plate.holes,
     into=motor.screw_holes)`).
     NEMA 23 is through-bolted: its `screws` are the drawing's Ø5.0 holes through its `flange_t` flange (typical
-    5mm), and the body behind is relieved at the corners so an M5 nut and washer sit behind each hole.
+    5mm), each `hole.clearance(M4, d=5*mm)` (R1: Novanta's 5.0 +/-0.25 clears an M4, not an M5), and the body behind
+    is relieved at the corners so a nut and washer (up to M5's) sit behind each hole.
 
     Its material is `stepper_motor`, an effective density: the solid body weighs what a motor does (280g for a
     NEMA 17-40, Leison/Hanpose 17HS4401)."""
@@ -61,7 +62,11 @@
         self.connector = Box(w, proud, h).at(0 * mm, -(f / 2 + proud / 2), -L)
         if s.tapped is not None:
             self.screw_holes = Holes(tapped(s.screw), _plain(s.tapped), at=s.pattern()).through(self.body.top)
-        else:  # NEMA 23: the drawing's Ø5.0 through the flange (the motor's own hole, not an ISO 273 fit)
+        elif s.screw is not None:  # NEMA 23 (R1): the drawing's Ø5.0 for its screw (M4), from the flange's back:
+            # the bolt's head behind the flange, in the relieved corner, its shank through into the plate
+            self.screw_holes = Holes(clearance(s.screw, d=_plain(s.flange_hole)), at=s.pattern()).through(
+                self.back_frame)
+        else:  # a spec of your own naming no screw: a bare hole (screw_fits names the field to add)
             self.screw_holes = Holes(_plain(s.flange_hole), at=s.pattern()).through(self.body.top)
         self.face_frame = Datum.frame(normal="+z")
         self.shaft_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.pilot_h)), normal="+z")

--- a/src/aicad/cards/nema_motor.py
+++ b/src/aicad/cards/nema_motor.py
@@ -3,8 +3,8 @@
 
 - `face(17)`: a 42.3mm flange, its 22.0mm pilot boss 2.0mm proud, four tapped holes on a 31.0mm square (M3 on
   metric motors, #4-40 UNC on inch ones), a 5mm shaft;
-- `face(23)`: a 56.4mm flange, its 38.1mm pilot boss 1.6mm proud, four 5mm through holes on a 47.14mm square (M5 or
-  #10 screws), a 6.35mm (1/4in) shaft.
+- `face(23)`: a 56.4mm flange, its 38.1mm pilot boss 1.6mm proud, four 5mm through holes on a 47.14mm square (M4
+  screws: the holes' 5.0 +/-0.25mm clears no M5; #10 near nominal), a 6.35mm (1/4in) shaft.
 
     from aicad.cards import nema_motor
     spec = nema_motor.face(17)
@@ -39,14 +39,14 @@
                          rule, sourced)
 from aicad.cards._core import plain, project_allowance, whole
 from aicad.cards._geometry import dot, fit_rectangle, mm_text, perpendiculars, xyz
-from aicad.catalog import M3, M5, Bolt
+from aicad.catalog import M3, M4, Bolt
 from aicad.core.units import Quantity, inch, mm
 
 register_card(Card(
     name="nema_motor",
     title="NEMA 17 and 23 stepper motor faces (NEMA ICS 16 flange sizes)",
     summary="A stepper's mounting face and the plate that carries it: the pilot boss (22.0mm on NEMA 17, 38.1mm on "
-            "NEMA 23) and the plate's hole for it, the screws' square (31.0mm, M3 or #4-40; 47.14mm, M5 or #10) "
+            "NEMA 23) and the plate's hole for it, the screws' square (31.0mm, M3 or #4-40; 47.14mm, M4 or #10) "
             "centred on the pilot; the pilot recess's depth, the screws' length and the flange seating flat.",
     keywords=("NEMA 17", "NEMA17", "NEMA 23", "NEMA23", "ICS 16", "stepper", "stepper motor", "NEMA", "motor mount",
               "motor plate"),
@@ -81,8 +81,12 @@
 CENTRE_PLAY = Source("aicad, from ISO 273's fine clearance for M3", "(3.2mm - 3mm) / 2: the play each way a close "
                      "clearance hole leaves the screw", "typical",
                      note="the pilot places the motor, so its screws' holes must be centred on it within that play")
-M5_TYPICAL = Source("the bolt a NEMA 23 flange's 5.0 to 5.2mm through holes take", "M5 (5mm), or #10 (4.83mm)",
-                    "typical", note="no maker drawing read names the bolt; the holes are a clearance for either")
+M4_TYPICAL = Source("the bolt a NEMA 23 flange's Ø5.0 +/-0.25mm through holes take", "M4 (4mm) at any tolerance; "
+                    "#10 (4.83mm) near nominal; not M5 (5mm)", "typical",
+                    url="https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2026/01/"
+                        "Nema23_motors_2022.pdf",
+                    note="no maker drawing read names the bolt; R1's research: the hole equals M5's nominal diameter "
+                         "rather than clearing it (Omega's 5.1 or 5.2 is the looser maker)")
 E_PLATE = Source("aicad working-to-a-standard, the motor plate example", "the plate thicker than the boss is tall",
                  "typical", note="a printed plate's pilot as a recess or through hole; nothing proud under the flange")
 _MOONS_URL = "https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf"
@@ -241,10 +245,10 @@
                        "#4-40 UNC on an inch one, from the plate side into the motor's tapped holes, as long as the "
                        f"plate is thick at the holes plus at most {TAPPED_17} (the threads' depth), so they clamp "
                        "before they bottom out.", NOVANTA_17)
-SCREWS_23 = Convention("flange-bolts", f"The bolts are named: {M5} typically (or #10 on an inch build; no maker "
-                       f"drawing names the bolt) through the flange's {FLANGE_HOLE_23} holes, into a tapped plate or "
-                       "through the plate's clearance holes to nuts, each reachable with a driver with the motor in "
-                       "place.", M5_TYPICAL)
+SCREWS_23 = Convention("flange-bolts", f"The bolts are named: {M4} (or #10 on an inch build; no maker drawing "
+                       f"names the bolt, and an M5 does not clear the hole at its tolerance) through the flange's "
+                       f"{FLANGE_HOLE_23} holes, into a tapped plate or through the plate's clearance holes to nuts, "
+                       "each reachable with a driver with the motor in place.", M4_TYPICAL)
 
 
 # --- the spec ------------------------------------------------------------------------------------------------------
@@ -311,7 +315,7 @@
 
 @dataclass(frozen=True)
 class Nema23(NemaFace):
-    """NEMA 23: M5 (or #10) bolts through the flange's `flange_hole` through holes."""
+    """NEMA 23: M4 (or #10) bolts through the flange's `flange_hole` through holes (R1: M5 does not clear them)."""
 
     conventions: ClassVar[tuple[Convention, ...]] = (PILOT_DEPTH, FLANGE_SEAT, SCREWS_23)
 
@@ -334,7 +338,7 @@
                       pilot_h=PILOT_H_17, shaft=SHAFT_17, shaft_length=SHAFT_L_17, flat_length=FLAT_L_17,
                       flat=FLAT_17, tapped=TAPPED_17, **common)
     if n == 23:
-        return Nema23("NEMA 23", size=23, screw=M5, flange=FLANGE_23, bolts=BOLTS_23, pilot=PILOT_23,
+        return Nema23("NEMA 23", size=23, screw=M4, flange=FLANGE_23, bolts=BOLTS_23, pilot=PILOT_23,
                       pilot_h=PILOT_H_23, shaft=SHAFT_23, shaft_length=SHAFT_L_23, flat_length=FLAT_L_23,
                       flat=FLAT_23, flange_hole=FLANGE_HOLE_23, **common)
     raise CardError(f"nema_motor.face({size!r}): the card has NEMA 17 and NEMA 23 faces: face(17) or face(23)",
```

  Notes on it:
  - `_stated` keeps the `under seat` check a counterbore has (a profile-made one has it; the rails had it): a bought part with a stated counterbore gets the same auto check, against the profile's min wall.
  - The NEMA 23's holes are drilled from `self.back_frame` (the flange's back, n −z): `self.body.bottom` is split by the relief stack there (a `ReferenceCardinalityError`).
  - `BearingBlock.through_holes` takes an explicit depth (the block's height): a spec-made `Holes` stops where it first comes out, and its drill would stop in a tap's drill.
  - The Keystone foot's counterbore is now the stated hole's own segment (the old `self.counterbore` feature goes; nothing outside `boards.py` read it).

- [ ] **Step 4: The pins.**

```diff
--- a/tests/parts/test_data.py
+++ b/tests/parts/test_data.py
@@ -26,7 +26,7 @@
     assert (m14.flange, m14.bolts, m14.tapped, m14.pilot, m14.length) == (35.3 * mm, 26 * mm, 3 * mm, 22 * mm, 36 * mm)
     assert (m23.flange, m23.bolts, m23.flange_hole, m23.pilot, m23.pilot_h, m23.shaft, m23.shaft_length,
             m23.flat) == (56.4 * mm, 47.14 * mm, 5 * mm, 38.1 * mm, 1.6 * mm, 6.35 * mm, 20.6 * mm, 5.8 * mm)
-    assert m23.tapped is None and m23.screw is M5 and m23.length == 55 * mm
+    assert m23.tapped is None and m23.screw is M4 and m23.length == 55 * mm  # R1: Novanta's Ø5.0 clears no M5
     assert data.nema(17, length=48 * mm).length == 48 * mm
 
 

--- a/tests/cards/test_nema_motor.py
+++ b/tests/cards/test_nema_motor.py
@@ -6,7 +6,7 @@
 
 import pytest
 
-from aicad import M3, M5, Assembly, Box, Extrude, Holes, Part, Sketch, build, clearance, deg, fit, mm
+from aicad import M3, M4, M5, Assembly, Box, Extrude, Holes, Part, Sketch, build, clearance, deg, fit, mm
 from aicad.cards import CardError, get_card, nema_motor, spec_call
 from aicad.cli import main
 from aicad.core.units import Quantity
@@ -170,7 +170,7 @@
         42.3 * mm, 31 * mm, 22 * mm, 2 * mm, 5 * mm, 4.5 * mm)
     assert (N23.flange, N23.bolts, N23.pilot, N23.pilot_h, N23.shaft, N23.flange_hole) == (
         56.4 * mm, 47.14 * mm, 38.1 * mm, 1.6 * mm, 6.35 * mm, 5 * mm)
-    assert N17.screw is M3 and N23.screw is M5
+    assert N17.screw is M3 and N23.screw is M4  # R1: the Ø5.0 +/-0.25 holes clear no M5
     for spec in (N17, N23):
         assert (spec.position, spec.centring, spec.pilot_headroom) == (0.2 * mm, 0.1 * mm, 0.2 * mm)
     assert str(N17) == "nema_motor NEMA 17" and str(N23) == "nema_motor NEMA 23"

--- a/tests/parts/test_bodies.py
+++ b/tests/parts/test_bodies.py
@@ -192,7 +192,7 @@
     _, rail = bodies["rail"]
     walls = sorted({(c[2], c[5]) for c in _cylinders(rail, 3.0)})
     assert walls == [(3.5, 8.0)]  # Ø6.0 x 4.5 deep from the rail's top (8)
-    assert sorted({(c[2], c[5]) for c in _cylinders(rail, 1.8)}) == [(0.0, 3.5)]  # loose M3 (3.6) below it
+    assert sorted({(c[2], c[5]) for c in _cylinders(rail, 1.75)}) == [(0.0, 3.5)]  # HIWIN's own Ø3.5 below it (R1)
 
 
 def test_the_carriage_has_the_drawings_extent(bodies):
```

- [ ] **Step 5: Run the tests.**

Run: `uv run pytest tests/holes/test_r1_bought_holes.py tests/parts/test_data.py tests/parts/test_bodies.py tests/parts/test_drive_bodies.py tests/parts/test_catalog.py tests/cards/test_nema_motor.py tests/holes/test_screw_fits.py tests/holes/test_spec.py tests/holes/test_checks.py tests/reach/test_reach.py tests/reach/test_g2b_reach.py tests/test_plotter_axis.py -q`
Expected: PASS.

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/hole/make.py src/aicad/checks.py src/aicad/access.py src/aicad/parts/data.py \
  src/aicad/parts/drive_data.py src/aicad/parts/screws.py src/aicad/parts/linear.py src/aicad/parts/rotary.py \
  src/aicad/parts/boards.py src/aicad/parts/motors.py src/aicad/cards/nema_motor.py \
  tests/holes/test_r1_bought_holes.py tests/parts/test_data.py tests/cards/test_nema_motor.py tests/parts/test_bodies.py
git commit -m "R1 Task 1: stated holes (hole.clearance d=, cbore=) and every bought part's holes from its spec's screw; NEMA 23 takes M4

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 2: Ball screws, ball nuts, support units and couplers (model: sonnet)

**Files:**
- Create: `src/aicad/parts/screw_data.py`, `src/aicad/parts/ballscrews.py`.
- Modify: `src/aicad/parts/data.py` (Misumi's couplers, the helical coupler's typical rating, `coupler(d1, d2, kind, od, spider)`), `src/aicad/parts/motors.py` (`Coupler(..., od=, spider=)`, a clamped coupler's cap screws), `src/aicad/parts/__init__.py`, `src/aicad/catalog/__init__.py` (`all_items`).
- Create: `tests/parts/test_r1_ballscrews.py`.
- Edit (pins, R1: the coupler kinds; the catalog's lookups gain the ball screws, nuts, support units and couplers, pre-ratified registry edits): `tests/parts/test_data.py:44`, `tests/test_catalog.py` (its `aicad.parts` import and the `"nut"`, `"screw"` rows), `tests/holes/test_catalog.py:99`, `tests/cards/test_wood_screws.py:547`.
- Run also: `tests/parts/test_data.py`, `tests/parts/test_bodies.py`, `tests/parts/test_catalog.py`, `tests/test_catalog.py`, `tests/holes/test_catalog.py`, `tests/cards/test_wood_screws.py`, `tests/reach/test_reach.py`, `tests/mech/test_lead_screw.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* Task 1's stated holes (`clearance(screw, d=, cbore=)`), `parts.data._BoughtIn`, `_refuse`, `_plain`, `PartError`, `drive_data.Factor`.
- *Produces:* `aicad.parts.screw_data` (specs, constants, `ball_screw`, `ball_nut`, `end_support`, the formula functions and limits of the Names table); `aicad.parts.BallScrew`, `BallNut`, `EndSupport`; `CouplerSpec.torque` etc. and `coupler(d1, d2, kind, od, spider)`. Task 8 reads `EndSupportSpec.style`, `.axial`, the `axis` ports, `CouplerSpec.torque`, `BallScrewSpec.root`, `.pitch_d`, `.play`, `.lead_error`, `.d`.

Decisions 6 to 10 hold the why; Measured 1 and 2 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_r1_ballscrews.py`:

```python
"""Ball screws, their nuts and support units, and the couplers that drive them (R1 spec §2, §7): the research's worked
numbers (critical speed, DN, buckling, back-driving, stall thrust), each part's envelope and ports, the BK10's holes
for M6 under its own counterbore, a screw assembled into a BK10 and a BF10 with no interference, Misumi's couplers by
class and rating."""
import math

import pytest

from aicad import M4, M6, Assembly, Box, Holes, N, Part, build, deg, hole, joint, kg, m, mm, no_interference, reach
from aicad import screw_fits, xyz
from aicad.parts import BallNut, BallScrew, Coupler, EndSupport, PartError, data, screw_data as sd


def test_the_screws_carry_hiwins_diameters_and_the_lower_rating():
    s = sd.SFU1204
    assert (s.d, s.lead, s.pitch_d, s.root) == (12 * mm, 4 * mm, 12.25 * mm, 9.792 * mm)
    assert s.ca.value == pytest.approx(5800) and s.ca.source is sd.PHIDGETS  # the lower published rating
    assert s.ca_alt.value == pytest.approx(8850) and s.ca_alt.source is sd.TBI_NUTS
    assert sd.SFU1605.ca.value == pytest.approx(860 * 9.80665) and sd.SFU1605.ca.source is sd.HIWIN_ROLLED
    assert (s.play, sd.SFU1605.play) == (0.05 * mm, 0.08 * mm) and s.lead_error == 0.05 * mm
    assert (s.nut, s.fixed, s.floating) == ("SFU1204", "BK10", "BF10")


def test_the_research_worked_numbers():
    """R1 §7: an SFU1204 over 450mm fixed-supported: 7,302rpm critical, DN 4,082rpm, about 4.5kN buckling; 3.5kg on a
    vertical 1204 back-drives it with about 20mN·m; a 2.26N·m motor stalls it at about 3.2kN (a BK10 is rated 3.1)."""
    s = sd.SFU1204
    assert sd.critical_speed(s.root.value, 450, "fixed-supported") == pytest.approx(7302, abs=1)
    assert sd.dn_speed(s.pitch_d.value) == pytest.approx(4082, abs=1)
    assert sd.buckling(s.root.value, 450, "fixed-supported") == pytest.approx(4540, rel=1e-3)
    eta1, eta2, theta = sd.efficiencies(4, 12.25)
    assert theta == pytest.approx(5.93, abs=0.01) and eta1 == pytest.approx(0.911, abs=1e-3)
    assert eta2 == pytest.approx(0.902, abs=1e-3)
    assert sd.backdrive_torque(3.5 * 9.80665, 4, eta2) * 1000 == pytest.approx(19.7, abs=0.1)  # mN·m
    assert sd.stall_thrust(2.26, 4, eta1) == pytest.approx(3234, abs=2)
    assert sd.BK10.axial.value == pytest.approx(3100) and sd.BK10.axial.source is sd.THK_UNITS
    assert sd.screw_yield(s.root.value) == pytest.approx(116 * 9.792 ** 2)
    assert sd.fixity(("fixed", "supported")) == "fixed-supported" and sd.fixity(("fixed",)) == "fixed-free"


def test_the_support_units_are_thks_envelopes():
    bk, bf, fk = sd.BK10, sd.BF10, sd.FK10
    assert (bk.length, bk.width, bk.height, bk.centre_h, bk.pitch) == (25 * mm, 60 * mm, 39 * mm, 22 * mm, 46 * mm)
    assert (bk.hole_d, bk.cbore_d, bk.cbore_h, bk.screw) == (6.6 * mm, 10.8 * mm, 5 * mm, M6)
    assert bf.bore == 8 * mm and bf.style == "supported" and bk.style == "fixed" and fk.shape == "flange"
    assert sd.FF10.screw.name == "M3" and sd.FK15.screw.name == "M5"


@pytest.fixture(scope="module")
def bodies():
    parts = {"screw": BallScrew("SFU1204", 450 * mm), "nut": BallNut("SFU1204"), "bk": EndSupport("BK10"),
             "bf": EndSupport("BF10"), "fk": EndSupport("FK10"), "ff": EndSupport("FF10")}
    from aicad import evaluate
    from aicad.kernel.faces import bounds

    return {k: [round(v, 2) for v in bounds(evaluate(p).shape)] for k, p in parts.items()}


def test_each_part_is_its_envelope(bodies):
    assert bodies["screw"] == [-6.0, -6.0, 0.0, 6.0, 6.0, 450.0]
    assert bodies["nut"] == [-20.0, -15.0, -10.0, 20.0, 15.0, 30.0]  # Ø40 flange, 30 across its flats, 40 long
    x0, y0, z0, x1, y1, z1 = bodies["bk"]
    assert (x0, x1, z0, z1) == (-30.0, 30.0, 0.0, 39.0)
    x0, y0, z0, x1, y1, z1 = bodies["fk"]
    assert (z1, x1 - x0) == (10.0, 42.0)


def test_the_nut_has_six_holes_for_its_m4_from_the_flanges_far_side():
    nut = BallNut("SFU1204").record()
    assert len(nut.holes.at) == 6 and nut.holes.spec.item is M4 and nut.holes.spec.bore_d == 4.5 * mm
    assert str(nut.holes.spec) == "hole.clearance(M4, d=4.5*mm)" and nut.screws.hardware is M4


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(600 * mm, 100 * mm, 15 * mm).at(0 * mm, 0 * mm, -15 * mm)
        u, c = sd.BK10.pitch.value / 2, sd.BK10.pitch_along.value / 2
        # under the BK10's four holes once it is turned -90deg about z at x = 200: its x along world -y
        self.taps = Holes(hole.tapped(M6), 12 * mm, at=[xyz(x=200 * mm + a * mm, y=b * mm) for a in (-c, c)
                                                        for b in (-u, u)]).through(self.slab.top)


class Drive(Assembly):
    """A BK10 at x = 200 (its bore along -x after the turn), the screw from it to a BF10, the coupler on its tip."""

    def build(self):
        self.base = Base()
        self.bk = EndSupport("BK10").at(200 * mm, 0 * mm, 0 * mm, turn=-90 * deg)
        self.screw = BallScrew("SFU1204", 450 * mm)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)

    def checks(self):
        for a, b in ((self.bk, self.screw), (self.bf, self.screw), (self.coupler, self.bk), (self.bk, self.base),
                     (self.bf, self.base)):
            yield no_interference(a, b)
        yield screw_fits(M6, 35 * mm, through=self.bk.holes, into=self.base.taps)
        yield reach(self.bk.holes)


@pytest.fixture(scope="module")
def drive():
    return build(Drive())


def test_a_screw_in_its_bk10_and_bf10_with_its_coupler(drive):
    assert drive.ok, [d.message for d in drive.diagnostics]
    assert all(c.passed for c in drive.checks), [c.message for c in drive.checks if not c.passed]
    [fit] = [c for c in drive.checks if c.name.startswith("screw_fits")]
    assert "M6x35 engages 7.5mm" in fit.message, fit.message  # 32.5 ears less the 5mm counterbore: a 27.5 grip


def test_the_bk10s_holes_are_its_own_for_m6():
    bk = EndSupport("BK10").record()
    assert str(bk.holes.spec) == "hole.clearance(M6, d=6.6*mm, cbore=(10.8*mm, 5*mm))"
    assert bk.screws.hardware is M6 and len(bk.holes.at) == 4  # 46 across, 13 along (THK's P, C1)


@pytest.mark.parametrize("call, words", [
    (lambda: BallScrew("SFU1208"), "SFU1204, SFU1605, SFU1610, SFU2005"),
    (lambda: EndSupport("BK8"), "BK10, BK12, BK15, BF10"),
    (lambda: BallScrew("SFU1204", 50 * mm).record(), "leaves no thread"),
])
def test_unknown_sizes_and_short_screws_are_refused(call, words):
    with pytest.raises(PartError) as exc:
        call()
    assert words in exc.value.message, exc.value.message


@pytest.mark.parametrize("kind, od, spider, name, torque", [
    ("slit", None, None, "COUPLER_SLIT_25_6_35X8", 2.0),  # the highest rated with the bores: the 25mm class
    ("slit", 20 * mm, None, "COUPLER_SLIT_20_6_35X8", 1.0),
    ("oldham", None, None, "COUPLER_OLDHAM_20_6_35X8", 1.2),
    ("jaw", None, None, "COUPLER_JAW_20R_6_35X8", 5.0),  # red, the stiffer spider, by default
    ("jaw", None, "blue", "COUPLER_JAW_20B_6_35X8", 1.8),
    ("helical", None, None, "COUPLER_6_35X8", 1.0),  # typical: taken as Misumi's 20mm slit coupling
])
def test_couplers_by_kind_and_class(kind, od, spider, name, torque):
    c = data.coupler(6.35 * mm, 8 * mm, kind, od, spider)
    assert c.name == name and c.torque.value == pytest.approx(torque)
    if kind != "helical":
        assert c.clamped and c.torque.source.kind == "maker"
    else:
        assert c.torque.source is data.HELICAL_RATED and c.torque.source.kind == "typical"


def test_a_slit_couplers_clamp_screws_are_cap_screws():
    c = Coupler(6.35 * mm, 8 * mm, kind="slit").record()
    assert c.set_a.hardware.name == "M3" and c.spec.stiffness.value == pytest.approx(380)
```

- [ ] **Step 2: Run them, see them fail.**

Run: `uv run pytest tests/parts/test_r1_ballscrews.py -q`
Expected: FAIL (`cannot import name 'BallNut' from 'aicad.parts'`).

- [ ] **Step 3: The data.** `src/aicad/parts/screw_data.py` (every number from `ball_screws.md` and the report's defaults table, each on its Source):

```python
"""The router's ball-screw drive, bought in (R1 spec §2, §3): rolled SFU ball screws and their DIN 69051 form-B nuts
(TBI's table, Hiwin's pitch and root diameters), the machined journal ends that mate THK's BK/BF and FK/FF support
units, the support units themselves (THK's tables: envelope, centre height, counterbored holes and their screw, the
bearing's ratings and stiffness), and the formulas and limits the makers publish for checking a screw drive: the
efficiencies (Hiwin), critical speed and buckling with their end fixity (THK), the DN limit (TBI), play and lead
error (THK, TBI; C7). Every value is a `Sourced` value or a `Factor` on its `Source`; where the makers disagree the
conservative one is the value and the other is noted (`*_alt`, `tolerance`).

The numbers come from docs/superpowers/research/research_notes/Router drive parts and tool tip/ball_screws.md and
the report's defaults table (retrieved 2026-10-12).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, Sourced, sourced
from aicad.catalog import M3, M4, M5, M6, Bolt
from aicad.core.units import N, Quantity, g, m, mm, require
from aicad.errors import caller_source
from aicad.parts.data import _BoughtIn, _refuse
from aicad.parts.drive_data import Factor

# --- sources --------------------------------------------------------------------------------------------------------

_TBI = "https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf"
_HIWIN = "https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf"
_THK_UNITS = "https://tech.thk.com/en/products/pdf/en_a15_319.pdf"
TBI_NUTS = Source("TBI Motion ball screw catalogue", "C76: SFNU/SFU (DIN 69051 form B) nuts, D/A/B/L/W/H/X, Ca, C0a, K; "
                  "C86: nut and shaft masses", "maker", url=_TBI)
HIWIN_SHAFT = Source("Hiwin Ballscrews Technical Information (S99TE22-2009)", "p. 43: pitch circle and root diameters "
                     "(12-4: 12.25, 9.792; 16-5 and 16-10: 16.6, 13.324; 20-5: 20.6, 17.324)", "maker", url=_HIWIN,
                     note="TBI publishes neither; TBI's 2.5mm ball on a 12x4 against Hiwin's 2.381 may put a clone's "
                          "root about 0.1mm under Hiwin's 9.792")
PHIDGETS = Source("Phidgets SFU01204 (product 654)", "'Static Load: 11.1 kN, Dynamic Load: 5.8 kN'", "typical",
                  url="https://www.phidgets.com/?prodid=654",
                  note="an unbranded SFU1204's lower published rating: TBI's own SFU01204-4 is 8.85 / 18.48kN")
HIWIN_ROLLED = Source("Hiwin Ballscrews Technical Information", "p. 155 FSZ rolled 16-5B1: Ca 860kgf, C0a 1760kgf; "
                      "p. 166-167 DIN 20-5K3: 1280kgf, 2410kgf", "maker", url=_HIWIN,
                      note="the lower published rating for a 16x5 and a 20x5 rolled nut; TBI's are 13.53/29.93 and "
                           "15.21/38.00kN")
NUT_SCREW = Source("the screw a DIN 69051 form-B flange's holes take", "X 4.5 M4, 5.5 M5, 6.6 M6: ISO 273's medium "
                   "clearances", "typical", note="assumed: standard practice; TBI's table names no screw")
THK_PLAY = Source("THK General Catalog A15-19, Table 13", "rolled screws' maximum axial clearance 0.05mm (6 to 12mm), "
                  "0.1mm (14 to 28mm)", "maker", url="https://tech.thk.com/en/products/pdf/en_a15_011.pdf",
                  note="TBI C07: 0.05 (Ø4-14), 0.08 (Ø15-40); Hiwin p.153: 0.02 (2-2.381 balls), 0.04 (3.175)")
TBI_PLAY = Source("TBI Motion ball screw catalogue", "C07, Table 1.3.5: rolled P0 maximum axial clearance 0.08mm for "
                  "Ø15 to 40", "maker", url=_TBI, note="THK allows 0.1mm for 14 to 28mm: R1's default is TBI's")
C7_LEAD = Source("C7 lead accuracy", "±50µm per 300mm (Hiwin rolled Table 7.1; TBI C64)", "maker", url=_HIWIN,
                 note="hobby SFU screws are sold as C7 (VXB)")
TBI_DN = Source("TBI Motion ball screw catalogue", "C16: 'For general industry (Rolled shaft) Dm x N <= 50,000'",
                "maker", url=_TBI, note="THK and Hiwin allow 70,000 (THK A15-33, Hiwin M33): R1's default is TBI's")
TBI_MU = Source("TBI Motion ball screw catalogue", "C02: friction coefficient 0.01 rolled, 0.005 ground", "maker",
                url=_TBI, note="Hiwin: 0.003 to 0.01")
HIWIN_EFF = Source("Hiwin Ballscrews Technical Information", "M3-M6: forward η1 = tanθ/tan(θ+β), reverse "
                   "η2 = tan(θ-β)/tanθ, θ = atan(l/πDm), β = atan μ; M19: T = F·l/(2π·η1); M20: back-driving "
                   "T = F·l·η2/(2π)", "maker", url=_HIWIN)
THK_SPEED = Source("THK General Catalog A15-32, eq. 7", "critical speed N = λ2·dr/L²·10⁷ rpm, x0.8 included: λ2 3.4 "
                   "fixed-free, 9.7 supported-supported, 15.1 fixed-supported, 21.9 fixed-fixed; L the span between "
                   "the bearings", "maker", url="https://tech.thk.com/en/products/pdfs/en_a15_032.pdf")
THK_BUCKLING = Source("THK General Catalog A15-30, eq. 5 and 6", "buckling P = η2·dr⁴/L²·10⁴ N, x0.5 included: η2 "
                      "1.3 fixed-free, 10 fixed-supported, 20 fixed-fixed; L the fixed bearing to the farthest nut "
                      "position; yield P2 = 116·dr²", "maker",
                      url="https://tech.thk.com/en/products/pdfs/en_a15_030.pdf",
                      note="TBI gives 5.1 (in kgf) for supported-supported, about 5 in N")
TBI_SLENDER = Source("TBI Motion ball screw catalogue", "C16: 'When ε, the ratio of screw length and shaft diameter "
                     "has exceeded 70, please contact' TBI", "maker", url=_TBI)
THK_UNITS = Source("THK General Catalog, support units BK, BF, FK, FF", "A15-332/333 (BK), 340/341 (BF), 336/337 "
                   "(FK), 342/343 (FF): envelope, centre height h1, holes and counterbores; A15-324: the bearings' "
                   "ratings and rigidity", "maker", url=_THK_UNITS,
                   note="TBI's BK sheet matches the BK10 in every dimension; its rigidity column (94 N/µm) is "
                        "mislabelled, so THK's 65 is the value")
THK_ENDS = Source("THK General Catalog, recommended shaft-end shapes", "A15-344 to 349: shape J (BK), H (FK), K "
                  "(BF, FF)", "maker", url=_THK_UNITS,
                  note="TBI and Hiwin draw the BK10's bearing journal 36mm (Hiwin's thread 12); THK's 39 leaves room "
                       "for the lock nut: R1's default, `journal=36*mm` for a clone")
UNIT_SCREW = Source("the screw a support unit's counterbored holes take", "Ø6.6 under Ø10.8 or Ø11: M6 cap screws; "
                    "Ø4.5 under Ø8: M4; Ø3.4 under Ø6.5: M3", "typical",
                    note="the research's reading of THK's counterbores (DIN 974-1's for M6, M4, M3)")
UNIT_ASSUMED = Source("a support unit's lid and collar", "THK's L1 and L3 as cylinders of its T and D", "typical",
                      note="assumed: the drawing's lid and lock nut modelled as one cylinder, its collar as another")


def _s(values, source: Source, unit: Quantity = mm) -> tuple:
    return tuple(sourced(v * unit, source) for v in values)


# --- the screws -----------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class BallScrewSpec(_BoughtIn):
    """A rolled ball screw (an SFU, TBI's DIN 69051 form-B family): `d` its outside, `lead`, `ball`; Hiwin's
    `pitch_d` (the balls' circle, Dm) and `root` (dr); its `nut` (a `BallNutSpec` name) and the support units its
    ends are machined for (`fixed`, `floating`); its nut's ratings `ca` and `c0a` (the lower published value for an
    unbranded nut, the other `ca_alt`, `c0a_alt`) and stiffness `nut_k`; `play` (the rolled nut's axial clearance,
    THK's and TBI's maximum) and `lead_error` (C7, per 300mm); `shaft_mass` per metre."""

    kind: ClassVar[str] = "ball_screw"
    aliases: ClassVar[tuple[str, ...]] = ("ball screw", "ballscrew", "sfu", "rolled ball screw")

    name: str
    d: Quantity
    lead: Quantity
    ball: Quantity
    pitch_d: Quantity
    root: Quantity
    ca: Quantity
    c0a: Quantity
    ca_alt: Quantity
    c0a_alt: Quantity
    nut_k: Quantity
    play: Quantity
    lead_error: Quantity
    shaft_mass: Quantity
    nut: str = ""
    fixed: str = ""  # the support unit its fixed end is machined for (THK shape J or H)
    floating: str | None = ""  # the floating end's (shape K); None: none (fixed-free, the far end a plain thread)
    journal: Quantity | None = None  # the fixed end's bearing journal, when not THK's (36mm on a TBI or Hiwin BK10)
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'BallScrew("{self.name}", length=...)'

    @property
    def hand(self) -> str:
        return "right"

    def extra(self) -> dict:
        return {"nut": self.nut, "ends": f"{self.fixed} / {self.floating or 'free'}"}

    def ends(self) -> tuple:
        """`(FixedEnd, FloatingEnd or None)`: the journals its ends are machined for."""
        return FIXED_ENDS[self.fixed], (FLOATING_ENDS[self.floating] if self.floating else None)

    @property
    def end_length(self) -> Quantity:
        """The fixed end's journals' whole length (bearing journal + motor journal) beyond the thread."""
        fixed, _ = self.ends()
        e = self.journal if self.journal is not None else fixed.e
        return Quantity(e.value + fixed.f.value, "length")


def _screw(name, d, lead, ball, pd, root, ratings, alt, k, play, play_src, kg_m, nut, fixed, floating):
    """`ratings` (Ca, C0a in kN) on their `Source`, `alt` the other source's (kN)."""
    (ca, c0a, src), (ca2, c0a2, src2) = ratings, alt
    return BallScrewSpec(name, *_s((d, lead, ball), TBI_NUTS), *_s((pd, root), HIWIN_SHAFT),
                         sourced(ca * 1000 * N, src), sourced(c0a * 1000 * N, src),
                         sourced(ca2 * 1000 * N, src2), sourced(c0a2 * 1000 * N, src2),
                         sourced(Quantity(k * 1000, "stiffness"), TBI_NUTS), sourced(play * mm, play_src),
                         sourced(0.05 * mm, C7_LEAD), sourced(kg_m * 1000 * g / m, TBI_NUTS), nut, fixed, floating)


_K = 9.80665e-3  # kN per kgf
SFU1204 = _screw("SFU1204", 12, 4, 2.5, 12.25, 9.792, (5.8, 11.1, PHIDGETS), (8.85, 18.48, TBI_NUTS), 255, 0.05,
                 THK_PLAY, 0.87, "SFU1204", "BK10", "BF10")
SFU1605 = _screw("SFU1605", 16, 5, 3.175, 16.6, 13.324, (860 * _K, 1760 * _K, HIWIN_ROLLED),
                 (13.53, 29.93, TBI_NUTS), 314, 0.08, TBI_PLAY, 1.56, "SFU1605", "BK12", "BF12")
SFU1610 = _screw("SFU1610", 16, 10, 3.175, 16.6, 13.324, (10.82, 23.55, TBI_NUTS), (10.82, 23.55, TBI_NUTS), 255,
                 0.08, TBI_PLAY, 1.56, "SFU1610", "BK12", "BF12")
SFU2005 = _screw("SFU2005", 20, 5, 3.175, 20.6, 17.324, (1280 * _K, 2410 * _K, HIWIN_ROLLED),
                 (15.21, 38.00, TBI_NUTS), 382, 0.08, TBI_PLAY, 2.45, "SFU2005", "BK15", "BF15")
BALL_SCREWS = {s.name: s for s in (SFU1204, SFU1605, SFU1610, SFU2005)}


def ball_screw(name: str = "SFU1204", *, fixed: str | None = None, floating: str | None = "",
               journal: Quantity | None = None) -> BallScrewSpec:
    """A rolled SFU ball screw by name, its ends machined for the support units `fixed` (default the size's BK) and
    `floating` (its BF; an FF; None for none), `journal` the fixed end's bearing journal when not THK's (36*mm)."""
    source = caller_source()
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in BALL_SCREWS:
        _refuse("BallScrew", name, ", ".join(BALL_SCREWS) + " (rolled SFU, C7)",
                "BallScrew(spec=BallScrewSpec(...)) from your screw's drawing")
    spec = BALL_SCREWS[key]
    if fixed is None and floating == "" and journal is None:
        return spec
    fixed = spec.fixed if fixed is None else fixed
    floating = spec.floating if floating == "" else floating
    if fixed not in FIXED_ENDS:
        _refuse("BallScrew fixed end", fixed, f"fixed ends for {', '.join(FIXED_ENDS)}", "fixed=\"BK10\"")
    if floating is not None and floating not in FLOATING_ENDS:
        _refuse("BallScrew floating end", floating, f"floating ends for {', '.join(FLOATING_ENDS)}, or None (no "
                "floating end: fixed-free)", "floating=\"BF10\"")
    if abs(FIXED_ENDS[fixed].bearing.value - FIXED_ENDS[spec.fixed].bearing.value) > 1e-9:
        _refuse(f"BallScrew {spec.name} fixed end", fixed, f"{spec.name}'s fixed ends take a "
                f"{FIXED_ENDS[spec.fixed].bearing.value:g}mm journal: "
                f"{', '.join(k for k, v in FIXED_ENDS.items() if v.bearing == FIXED_ENDS[spec.fixed].bearing)}",
                "the units for its size")
    if journal is not None:
        journal = require(journal, "length", "BallScrew journal", source)
    import dataclasses

    return dataclasses.replace(spec, fixed=fixed, floating=floating, journal=journal)


# --- the nuts -------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class BallNutSpec(_BoughtIn):
    """A DIN 69051 form-B flange nut (TBI's SFU/SFNU): for a `screw_d` screw, its body `body_d`, a round `flange_d`
    flange `flange_t` thick with two flats `flats` apart, `length` overall; `holes` (6) x `hole_d` on a `pcd` circle,
    one each end of the axis along the flats and four at 45deg to it, for its `screw`; `mass`."""

    kind: ClassVar[str] = "ball_nut"
    aliases: ClassVar[tuple[str, ...]] = ("ball nut", "ballnut", "sfu nut", "ball screw nut", "din 69051")

    name: str
    screw_d: Quantity
    body_d: Quantity
    flange_d: Quantity
    flange_t: Quantity
    length: Quantity
    pcd: Quantity
    flats: Quantity
    hole_d: Quantity
    mass: Quantity
    holes: int = 6
    screw: Bolt | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'BallNut("{self.name}")'

    def extra(self) -> dict:
        return {"holes": self.holes, **({"screw": f"{self.screw.name} ({NUT_SCREW.where})"} if self.screw else {})}

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The holes' centres about the nut's axis (u along the flats): 0, 45, 135, 180, 225, 315deg."""
        r = self.pcd.value / 2
        return [(Quantity(round(r * math.cos(math.radians(a)), 9), "length"),
                 Quantity(round(r * math.sin(math.radians(a)), 9), "length")) for a in (0, 45, 135, 180, 225, 315)]


def _nut(name, values, kg, screw) -> BallNutSpec:
    return BallNutSpec(name, *_s(values, TBI_NUTS), sourced(kg * 1000 * g, TBI_NUTS), screw=screw)


#                       d   D   A   B   L   W   H   X
NUT_1204 = _nut("SFU1204", (12, 24, 40, 10, 40, 32, 30, 4.5), 0.13, M4)
NUT_1605 = _nut("SFU1605", (16, 28, 48, 10, 45, 38, 40, 5.5), 0.183, M5)
NUT_1610 = _nut("SFU1610", (16, 28, 48, 10, 57, 38, 40, 5.5), 0.215, M5)
NUT_2005 = _nut("SFU2005", (20, 36, 58, 10, 51, 47, 44, 6.6), 0.306, M6)
BALL_NUTS = {n.name: n for n in (NUT_1204, NUT_1605, NUT_1610, NUT_2005)}


def ball_nut(name: str = "SFU1204") -> BallNutSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in BALL_NUTS:
        _refuse("BallNut", name, ", ".join(BALL_NUTS) + " (DIN 69051 form B, TBI)",
                "BallNut(spec=BallNutSpec(...)) from your nut's drawing")
    return BALL_NUTS[key]


# --- the journal ends -----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FixedEnd:
    """A fixed end's journal (THK shape J for a BK, H for an FK): from the shoulder out, the bearing journal `bearing`
    (h7) of length `e` whose outer `thread_l` is threaded `thread` for the lock nut, then the motor journal `motor`
    (h7) of length `f`."""

    unit: str
    bearing: Quantity
    e: Quantity
    thread: str
    thread_l: Quantity
    motor: Quantity
    f: Quantity


@dataclass(frozen=True)
class FloatingEnd:
    """A floating end's journal (THK shape K, for a BF or an FF): `d` (h7) of length `e` from the shoulder, its
    snap ring's groove `groove_d` x `groove_w` with its shoulder-side edge `groove_at` from the shoulder."""

    unit: str
    d: Quantity
    e: Quantity
    groove_d: Quantity
    groove_w: Quantity
    groove_at: Quantity


FIXED_ENDS = {
    "BK10": FixedEnd("BK10", *_s((10, 39), THK_ENDS), "M10x1", *_s((16, 8, 15), THK_ENDS)),
    "BK12": FixedEnd("BK12", *_s((12, 39), THK_ENDS), "M12x1", *_s((14, 10, 15), THK_ENDS)),
    "BK15": FixedEnd("BK15", *_s((15, 40), THK_ENDS), "M15x1", *_s((12, 12, 20), THK_ENDS)),
    "FK10": FixedEnd("FK10", *_s((10, 36), THK_ENDS), "M10x1", *_s((11, 8, 15), THK_ENDS)),
    "FK12": FixedEnd("FK12", *_s((12, 36), THK_ENDS), "M12x1", *_s((11, 10, 15), THK_ENDS)),
    "FK15": FixedEnd("FK15", *_s((15, 49), THK_ENDS), "M15x1", *_s((13, 12, 20), THK_ENDS)),
}
FLOATING_ENDS = {
    "BF10": FloatingEnd("BF10", *_s((8, 10, 7.6, 0.9, 7.9), THK_ENDS)),
    "BF12": FloatingEnd("BF12", *_s((10, 11, 9.6, 1.15, 9.15), THK_ENDS)),
    "BF15": FloatingEnd("BF15", *_s((15, 13, 14.3, 1.15, 10.15), THK_ENDS)),
}
FLOATING_ENDS.update({"FF" + k[2:]: FloatingEnd("FF" + k[2:], *(getattr(v, f) for f in
                                                                 ("d", "e", "groove_d", "groove_w", "groove_at")))
                      for k, v in list(FLOATING_ENDS.items())})


# --- the support units ----------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class EndSupportSpec(_BoughtIn):
    """A ball screw's support unit (THK): `style` "fixed" (BK, FK: an angular-contact pair, the axial load's) or
    "supported" (BF, FF: one deep-groove bearing, free along the axis); `shape` "block" (BK, BF: a housing `length`
    along the screw, `width` across with ears `ear_h` tall and a raised middle `body_w` wide to `height`, the bore
    `centre_h` over its base, `holes` x `hole_d` under `cbore_d` x `cbore_h` counterbores `pitch` apart across and
    `pitch_along` along) or "flange" (FK, FF: a `width`-square flange turned to `flange_d`, `flange_t` thick, a
    `pilot` spigot, `length` overall, the holes on a `pcd` circle); its `bore` (the journal it takes), the lid
    (`lid_l` long, `lid_d` across) and collar (`collar_l`, `collar_d`) either side; the bearing's dynamic rating `ca`,
    its permissible axial load `axial` (fixed) or radial `c0` (supported), its axial `rigidity` (fixed), `mass`."""

    kind: ClassVar[str] = "end_support"
    aliases: ClassVar[tuple[str, ...]] = ("end support", "support unit", "bk", "bf", "fk", "ff", "ball screw support")

    name: str
    style: str
    shape: str
    bore: Quantity
    length: Quantity
    width: Quantity
    height: Quantity
    hole_d: Quantity
    cbore_d: Quantity
    cbore_h: Quantity
    pitch: Quantity
    mass: Quantity
    ca: Quantity
    axial: Quantity | None = None
    c0: Quantity | None = None
    rigidity: Quantity | None = None
    centre_h: Quantity | None = None
    body_w: Quantity | None = None
    ear_h: Quantity | None = None
    pitch_along: Quantity | None = None
    holes: int = 4
    flange_d: Quantity | None = None
    flange_t: Quantity | None = None
    pilot: Quantity | None = None
    lid_l: Quantity | None = None
    lid_d: Quantity | None = None
    collar_l: Quantity | None = None
    collar_d: Quantity | None = None
    bearing: str = ""
    screw: Bolt | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'EndSupport("{self.name}")'

    def extra(self) -> dict:
        return {"bearing": self.bearing, **({"screw": f"{self.screw.name} ({UNIT_SCREW.where})"} if self.screw else {})}


def _bk(name, d, L, L1, L3, B, H, h1, B1, H1, P, C1, d1, d2, h, T, D, bearing, ca, axial, k, kg, screw=M6):
    v = lambda x: sourced(x * mm, THK_UNITS)  # noqa: E731
    return EndSupportSpec(name, "fixed", "block", v(d), v(L), v(B), v(H), v(d1), v(d2), v(h), v(P),
                          sourced(kg * 1000 * g, THK_UNITS), sourced(ca * 1000 * N, THK_UNITS),
                          axial=sourced(axial * 1000 * N, THK_UNITS),
                          rigidity=sourced(Quantity(k * 1000, "stiffness"), THK_UNITS), centre_h=v(h1), body_w=v(B1),
                          ear_h=v(H1),
                          pitch_along=v(C1), lid_l=sourced(L1 * mm, UNIT_ASSUMED), lid_d=sourced(T * mm, UNIT_ASSUMED),
                          collar_l=sourced(L3 * mm, UNIT_ASSUMED), collar_d=sourced(D * mm, UNIT_ASSUMED),
                          bearing=bearing, screw=screw)


def _bf(name, d, L, B, H, h1, B1, H1, P, d1, d2, h, bearing, c, c0, kg, screw=M6):
    v = lambda x: sourced(x * mm, THK_UNITS)  # noqa: E731
    return EndSupportSpec(name, "supported", "block", v(d), v(L), v(B), v(H), v(d1), v(d2), v(h), v(P),
                          sourced(kg * 1000 * g, THK_UNITS), sourced(c * 1000 * N, THK_UNITS),
                          c0=sourced(c0 * 1000 * N, THK_UNITS), centre_h=v(h1), body_w=v(B1), ear_h=v(H1), holes=2,
                          bearing=bearing,
                          screw=screw)


def _fk(name, d, L, H, D, A, pcd, B, d1, d2, h, bearing, ca, axial, k, kg, screw):
    v = lambda x: sourced(x * mm, THK_UNITS)  # noqa: E731
    return EndSupportSpec(name, "fixed", "flange", v(d), v(L), v(B), v(A), v(d1), v(d2), v(h), v(pcd),
                          sourced(kg * 1000 * g, THK_UNITS), sourced(ca * 1000 * N, THK_UNITS),
                          axial=sourced(axial * 1000 * N, THK_UNITS),
                          rigidity=sourced(Quantity(k * 1000, "stiffness"), THK_UNITS), flange_d=v(A), flange_t=v(H),
                          pilot=v(D), bearing=bearing, screw=screw)


def _ff(name, d, L, H, D, A, pcd, B, d1, d2, h, bearing, c, c0, kg, screw):
    v = lambda x: sourced(x * mm, THK_UNITS)  # noqa: E731
    return EndSupportSpec(name, "supported", "flange", v(d), v(L), v(B), v(A), v(d1), v(d2), v(h), v(pcd),
                          sourced(kg * 1000 * g, THK_UNITS), sourced(c * 1000 * N, THK_UNITS),
                          c0=sourced(c0 * 1000 * N, THK_UNITS), flange_d=v(A), flange_t=v(H), pilot=v(D),
                          bearing=bearing, screw=screw)


#           name   d  L  L1 L3 B   H   h1 B1  H1    P   C1  d1   d2    h    T   D     bearing       Ca    axial k   kg
BK10 = _bk("BK10", 10, 25, 5, 5, 60, 39, 22, 34, 32.5, 46, 13, 6.6, 10.8, 5, 16, 13.9, "7000 DF P5", 6.08, 3.1, 65,
           0.39)
BK12 = _bk("BK12", 12, 25, 5, 5, 60, 43, 25, 35, 32.5, 46, 13, 6.6, 10.8, 1.5, 19, 14.9, "7001 DF P5", 6.66, 3.25,
           88, 0.41)
BK15 = _bk("BK15", 15, 27, 6, 6, 70, 48, 28, 40, 38, 54, 15, 6.6, 11, 6.5, 22, 19.5, "7002 DF P5", 7.6, 4, 100, 0.57)
#           name   d  L   B   H   h1 B1  H1    P   d1   d2    h    bearing          C     C0    kg
BF10 = _bf("BF10", 8, 20, 60, 39, 22, 34, 32.5, 46, 6.6, 10.8, 5, "608ZZ, C8 ring", 3.35, 1.4, 0.29)
BF12 = _bf("BF12", 10, 20, 60, 43, 25, 35, 32.5, 46, 6.6, 10.8, 1.5, "6000ZZ, C10 ring", 4.55, 1.96, 0.30)
BF15 = _bf("BF15", 15, 20, 70, 48, 28, 40, 38, 54, 6.6, 11, 6.5, "6002ZZ, C15 ring", 5.6, 2.84, 0.38)
#           name   d  L   H  D   A   PCD B   d1   d2   h    bearing       Ca    axial k   kg    screw
FK10 = _fk("FK10", 10, 27, 10, 34, 52, 42, 42, 4.5, 8, 4, "7000 DF P5", 6.08, 3.1, 65, 0.21, M4)
FK12 = _fk("FK12", 12, 27, 10, 36, 54, 44, 44, 4.5, 8, 4, "7001 DF P5", 6.66, 3.25, 88, 0.22, M4)
FK15 = _fk("FK15", 15, 32, 15, 40, 63, 50, 52, 5.5, 9.5, 6, "7002 DF P5", 7.6, 4, 100, 0.39, M5)
#           name   d   L   H  D   A   PCD B   d1   d2   h    bearing           C     C0    kg    screw
FF10 = _ff("FF10", 8, 12, 7, 28, 43, 35, 35, 3.4, 6.5, 4, "608ZZ, C8 ring", 3.35, 1.4, 0.07, M3)
FF12 = _ff("FF12", 10, 15, 7, 34, 52, 42, 42, 4.5, 8, 4, "6000ZZ, C10 ring", 4.55, 1.96, 0.11, M4)
FF15 = _ff("FF15", 15, 17, 9, 40, 63, 50, 52, 5.5, 9.5, 5.5, "6002ZZ, C15 ring", 5.6, 2.84, 0.20, M5)
END_SUPPORTS = {s.name: s for s in (BK10, BK12, BK15, BF10, BF12, BF15, FK10, FK12, FK15, FF10, FF12, FF15)}


def end_support(name: str = "BK10") -> EndSupportSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in END_SUPPORTS:
        _refuse("EndSupport", name, ", ".join(END_SUPPORTS) + " (THK)",
                "EndSupport(spec=EndSupportSpec(...)) from your unit's drawing")
    return END_SUPPORTS[key]


# --- the checks' formulas and limits (R1 spec §3) ----------------------------------------------------------------------

MU_ROLLED = Factor(0.01, TBI_MU)
DN_ROLLED = Factor(50_000.0, TBI_DN)  # Dm (mm) x n (rpm)
SLENDER = Factor(70.0, TBI_SLENDER)
SPEED_FACTOR = {"fixed-free": 3.4, "supported-supported": 9.7, "fixed-supported": 15.1, "fixed-fixed": 21.9}
BUCKLING_FACTOR = {"fixed-free": 1.3, "supported-supported": 5.0, "fixed-supported": 10.0, "fixed-fixed": 20.0}
YIELD_FACTOR = Factor(116.0, THK_BUCKLING)  # N per mm² of root area: 116·dr² (147MPa)


def efficiencies(lead: float, pitch_d: float, mu: float = MU_ROLLED.value) -> tuple[float, float, float]:
    """`(η1, η2, θ deg)` (Hiwin M3-M6): a ball screw's forward and reverse efficiency at lead `lead` and pitch
    circle `pitch_d` (mm), friction `mu`; η2 0 when the lead angle is under the friction angle (it cannot back-drive)."""
    theta = math.atan(lead / (math.pi * pitch_d))
    beta = math.atan(mu)
    eta1 = math.tan(theta) / math.tan(theta + beta)
    eta2 = max(math.tan(theta - beta) / math.tan(theta), 0.0)
    return eta1, eta2, math.degrees(theta)


def critical_speed(root: float, span: float, fixity: str) -> float:
    """THK eq. 7 (x0.8 included): the critical speed (rpm) of a screw of root `root` over `span` (mm) between its
    bearings, its ends `fixity` ("fixed-supported", ...)."""
    return SPEED_FACTOR[fixity] * root / span ** 2 * 1e7


def dn_speed(pitch_d: float, limit: float = DN_ROLLED.value) -> float:
    """TBI C16: the highest rpm a rolled screw of pitch circle `pitch_d` (mm) runs at, Dm·n ≤ `limit`."""
    return limit / pitch_d


def buckling(root: float, length: float, fixity: str) -> float:
    """THK eq. 5 (x0.5 included): the permissible compressive load (N) on a screw of root `root` over `length`
    (mm, the fixed bearing to the farthest nut position)."""
    return BUCKLING_FACTOR[fixity] * root ** 4 / length ** 2 * 1e4


def screw_yield(root: float) -> float:
    """THK eq. 6: the permissible tensile or compressive load (N) of the shaft's root, 116·dr²."""
    return YIELD_FACTOR.value * root ** 2


def stall_thrust(holding: float, lead: float, eta1: float) -> float:
    """The thrust (N) a motor's holding torque `holding` (N·m) drives through lead `lead` (mm) at `eta1`: the crash
    case, F = 2π·T·η1/l (from Hiwin M19)."""
    return 2 * math.pi * holding * 1000 * eta1 / lead


def backdrive_torque(force: float, lead: float, eta2: float) -> float:
    """Hiwin M20: the torque (N·m) a load `force` (N) along the screw puts on it through lead `lead` (mm) at
    reverse efficiency `eta2`, T = F·l·η2/(2π)."""
    return force * lead / 1000 * eta2 / (2 * math.pi)


def fixity(ends: tuple) -> str:
    """The end fixity of a screw held by `ends` (each "fixed", "supported" or None): "fixed-supported", ..."""
    kinds = sorted(e for e in ends if e is not None)
    if kinds == ["fixed", "supported"]:
        return "fixed-supported"
    if kinds == ["fixed", "fixed"]:
        return "fixed-fixed"
    if kinds == ["supported", "supported"]:
        return "supported-supported"
    if kinds == ["fixed"]:
        return "fixed-free"
    return "free"


ITEMS = [*BALL_SCREWS.values(), *BALL_NUTS.values(), *END_SUPPORTS.values()]

__all__ = [
    "BALL_NUTS", "BALL_SCREWS", "BF10", "BF12", "BF15", "BK10", "BK12", "BK15", "BUCKLING_FACTOR", "BallNutSpec",
    "BallScrewSpec", "DN_ROLLED", "END_SUPPORTS", "EndSupportSpec", "FF10", "FF12", "FF15", "FIXED_ENDS", "FK10",
    "FK12", "FK15", "FLOATING_ENDS", "FixedEnd", "FloatingEnd", "MU_ROLLED", "NUT_1204", "NUT_1605", "NUT_1610",
    "NUT_2005", "SFU1204", "SFU1605", "SFU1610", "SFU2005", "SLENDER", "SPEED_FACTOR", "YIELD_FACTOR",
    "backdrive_torque", "ball_nut", "ball_screw", "buckling", "critical_speed", "dn_speed", "efficiencies",
    "end_support", "fixity", "screw_yield", "stall_thrust",
]
```

- [ ] **Step 4: The parts.** `src/aicad/parts/ballscrews.py`:

```python
"""Ball screws, their nuts and their support units as parts (R1 spec §2): `BallScrew` (its thread a plain cylinder of
its outside, its machined journal ends THK's shapes), `BallNut` (the DIN 69051 form-B flange), `EndSupport` (THK's
BK, BF, FK and FF envelopes, their counterbored holes for their screw). Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Holes
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, mm
from aicad.core.xyz import xyz
from aicad.hole import clearance
from aicad.parts.data import PartError, _plain
from aicad.parts.screw_data import (NUT_1204, SFU1204, BK10, BallNutSpec, BallScrewSpec, EndSupportSpec, ball_nut,
                                    ball_screw, end_support)
from aicad.errors import caller_source


class BallScrew(Part):
    """A rolled ball screw (`BallScrew("SFU1204", length=400*mm)`), along +z from its floating end's tip at z = 0 to
    its motor journal's tip at `length`: the floating journal (THK shape K: `floating`'s Ø and its snap ring's
    groove), the thread (its outside, a plain cylinder), the fixed end's bearing journal (`journal` long, default
    THK's 39 for a BK10; 36 for a TBI or Hiwin clone), its M10x1 lock-nut thread drawn plain, the motor journal.
    `fixed` and `floating` name the support units the ends are machined for (default the spec's, BK10/BF10 on a
    1204); `floating=None` leaves the far end a plain thread (fixed-free). Ports `bottom` (n −z), `float_shoulder`
    (the floating journal's shoulder, n −z: `joint(self.screw.float_shoulder, self.bf.shoulder)`), `shoulder` (the
    fixed end's, n +z: `joint(self.screw.shoulder, self.bk.shoulder)`), `motor_tip` (n +z: the coupler's seat),
    `centre`; `.thread_start`, `.thread_end` (z of the thread, mm) and `.lead`."""

    process = "none"
    material = "steel"
    spec: BallScrewSpec = SFU1204
    length: Length = 400 * mm

    def __init__(self, name=None, length=None, *, fixed=None, floating="", journal=None, **params):
        if name is not None or fixed is not None or floating != "" or journal is not None:
            params["spec"] = ball_screw("SFU1204" if name is None else name, fixed=fixed, floating=floating,
                                        journal=journal)
        if length is not None:
            params["length"] = length
        super().__init__(**params)

    @property
    def lead(self) -> Quantity:
        return self.spec.lead

    def build(self):
        s = self.spec
        fixed, floating = s.ends()
        e = _plain(s.journal) if s.journal is not None else _plain(fixed.e)
        f = _plain(fixed.f)
        start = _plain(floating.e) if floating is not None else 0 * mm
        shoulder = self.length - e - f
        if not (shoulder - start).value > 0:
            raise PartError(f"BallScrew length {self.length} leaves no thread between its ends ({start} and "
                            f"{e + f}): a longer screw", source=caller_source())
        self.thread_start, self.thread_end = start.value, shoulder.value
        if floating is not None:
            at, w = _plain(floating.groove_at), _plain(floating.groove_w)
            self.float_tip = Cylinder(_plain(floating.d) / 2, start - at - w)
            self.groove = Cylinder(_plain(floating.groove_d) / 2, w).at(0 * mm, 0 * mm, start - at - w)
            self.float_journal = Cylinder(_plain(floating.d) / 2, at).at(0 * mm, 0 * mm, start - at)
        self.thread = Cylinder(_plain(s.d) / 2, shoulder - start).at(0 * mm, 0 * mm, start)
        self.bearing_journal = Cylinder(_plain(fixed.bearing) / 2, e).at(0 * mm, 0 * mm, shoulder)
        self.motor_journal = Cylinder(_plain(fixed.motor) / 2, f).at(0 * mm, 0 * mm, shoulder + e)
        self.bottom_frame = Datum.frame(normal="-z")
        self.float_frame = Datum.frame(at=(0 * mm, 0 * mm, start), normal="-z")
        self.shoulder_frame = Datum.frame(at=(0 * mm, 0 * mm, shoulder), normal="+z")
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, self.length), normal="+z")
        self.centre_frame = Datum.frame(at=(0 * mm, 0 * mm, (start + shoulder) / 2), normal="+z")
        self.port("bottom", self.bottom_frame, hardware=s)
        self.port("float_shoulder", self.float_frame)
        self.port("shoulder", self.shoulder_frame)
        self.port("motor_tip", self.tip_frame)
        self.port("centre", self.centre_frame)


class BallNut(Part):
    """A ball screw's DIN 69051 form-B nut (`BallNut("SFU1204")`, TBI's table): the flange's body-side face at z = 0,
    the flange below it (round, two flats across y), the body rising from it, its bore the screw's outside (the screw
    touches it). Ports `flange` (that face, n +z: `joint(self.table.nut_seat, self.nut.flange)`), `screws` (its six
    holes for its `screw`, `hole.clearance(M4, d=4.5*mm)` on a 1204, from the flange's far side so the heads bear
    on it: `screw_fits(M4, 16*mm, through=self.nut.holes, into=self.table.nut_taps)`)."""

    process = "none"
    material = "steel"
    spec: BallNutSpec = NUT_1204

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = ball_nut(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        t, r, half = _plain(s.flange_t), _plain(s.flange_d) / 2, _plain(s.flats) / 2
        self.flange_disc = Cylinder(r, t).at(0 * mm, 0 * mm, -t)
        # each flat a cut down from the flange's body-side face (a cut runs against its plane's n)
        self.flat_a_frame = Datum.frame(at=(0 * mm, half + r / 2, 0 * mm), normal="+z")
        self.flat_b_frame = Datum.frame(at=(0 * mm, -half - r / 2, 0 * mm), normal="+z")
        self.flat_a = Extrude(Sketch.rect(2 * r, r).on(self.flat_a_frame), t, cut=True)
        self.flat_b = Extrude(Sketch.rect(2 * r, r).on(self.flat_b_frame), t, cut=True)
        self.body = Cylinder(_plain(s.body_d) / 2, _plain(s.length) - t)
        self.bore = Holes(_plain(s.screw_d)).through(self.body.top)
        made = clearance(s.screw, d=_plain(s.hole_d)) if s.screw is not None else _plain(s.hole_d)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -t), normal="-z")
        self.holes = Holes(made, at=s.pattern()).through(self.under)
        self.flange_frame = Datum.frame(normal="+z")
        self.port("flange", self.flange_frame, hardware=s)
        self.port("screws", self.holes, **({"hardware": s.screw} if s.screw is not None else {}))


class EndSupport(Part):
    """A ball screw's support unit (`EndSupport("BK10")`, THK): a block unit (BK, BF) stands on its base at z = 0,
    its bore along +y at `centre_h` (22mm on a BK10/BF10), its housing `length` along y and `width` across x (ears
    `ear_h` tall, the raised middle `body_w` wide to `height`), its counterbored holes from the ears' top for its
    `screw` (M6 under Ø10.8 x 5 on a BK10: `hole.clearance(M6, d=6.6*mm, cbore=(10.8*mm, 5*mm))`); a fixed unit's
    lid (lock nut) on +y and collar on −y. A flange unit (FK, FF) has its flange's mounting face at z = 0, its spigot
    below, the bore along +z. Ports `base` (n −z; a flange unit's flange face), `axis` (a frame on the bore's axis
    at the housing's middle, n along it), `shoulder` (the screw-side face, where a fixed unit's collar meets the
    screw's shoulder, n toward the screw: `joint(self.screw.shoulder, self.bk.shoulder)`), `screws` (its holes)."""

    process = "none"
    material = "steel"
    spec: EndSupportSpec = BK10

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = end_support(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        made = (clearance(s.screw, d=_plain(s.hole_d), cbore=(_plain(s.cbore_d), _plain(s.cbore_h)))
                if s.screw is not None else _plain(s.hole_d))
        if s.shape == "block":
            self._block(s, made)
        else:
            self._flange(s, made)

    def _block(self, s, made):
        L, W, h = _plain(s.length), _plain(s.width), _plain(s.centre_h)
        self.ears = Box(W, L, _plain(s.ear_h))
        self.middle = Box(_plain(s.body_w), L, _plain(s.height))
        y0 = -L / 2
        if s.lid_l is not None:  # a fixed unit: its lid and lock nut on +y, its collar on -y (the screw's side)
            self.lid = Cylinder(_plain(s.lid_d) / 2, _plain(s.lid_l)).at(0 * mm, L / 2, h, axis="+y")
            self.collar = Cylinder(_plain(s.collar_d) / 2, _plain(s.collar_l)).at(0 * mm, -L / 2, h, axis="-y")
            y0 = -L / 2 - _plain(s.collar_l)
        self.shoulder_frame = Datum.frame(at=(0 * mm, y0, h), normal="-y")
        self.bore = Holes(_plain(s.bore)).through(self.shoulder_frame)  # through the collar, housing and lid
        u = _plain(s.pitch) / 2
        along = [-_plain(s.pitch_along) / 2, _plain(s.pitch_along) / 2] if s.holes == 4 else [0 * mm]
        self.ear_top = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.ear_h)), normal="+z")
        self.holes = Holes(made, at=[xyz(x=x, y=y) for x in (-u, u) for y in along]).through(self.ear_top)
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, h), normal="+y")
        self.port("base", self.ears.bottom, hardware=s)
        self.port("axis", self.axis_frame)
        self.port("shoulder", self.shoulder_frame)
        self.port("screws", self.holes, **({"hardware": s.screw} if s.screw is not None else {}))

    def _flange(self, s, made):
        t, A, B = _plain(s.flange_t), _plain(s.flange_d), _plain(s.width)
        L = _plain(s.length)
        self.flange = Cylinder(A / 2, t)  # a B square with its corners turned to A: the disc less what is past B
        for i, (x, y) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
            setattr(self, f"side_frame_{i}", Datum.frame(at=(x * (B + A) / 2, y * (B + A) / 2, t), normal="+z"))
            setattr(self, f"side_{i}", Extrude(Sketch.rect(A, A).on(getattr(self, f"side_frame_{i}")), t, cut=True))
        self.spigot = Cylinder(_plain(s.pilot) / 2, L - t).at(0 * mm, 0 * mm, -(L - t))
        self.bore = Holes(_plain(s.bore)).through(self.flange.top)
        r = _plain(s.pitch) / 2 * 0.5 ** 0.5  # on the diagonals: a PCD as wide as the square
        self.holes = Holes(made, at=[xyz(x=x, y=y) for x in (-r, r) for y in (-r, r)]).through(self.flange.top)
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, -(L - t) / 2), normal="+z")
        self.shoulder_frame = Datum.frame(at=(0 * mm, 0 * mm, -(L - t)), normal="-z")
        self.port("base", self.flange.bottom, hardware=s)
        self.port("axis", self.axis_frame)
        self.port("shoulder", self.shoulder_frame)
        self.port("screws", self.holes, **({"hardware": s.screw} if s.screw is not None else {}))
```

- [ ] **Step 5: The couplers.** In `src/aicad/parts/data.py`, the imports become `from aicad.catalog import M2_5, M3, M4, M5, Bearing, Bolt` and `from aicad.core.units import N, Quantity, deg, m, mm, require, value_text`; then apply:

```diff
--- a/src/aicad/parts/data.py
+++ b/src/aicad/parts/data.py
@@ -100,6 +110,21 @@
                       url="https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2026/01/"
                           "Nema23_motors_2022.pdf",
                       note="R1 research: the hole equals M5's nominal diameter rather than clearing it")
+HELICAL_RATED = Source("a hobby D20L25 helical coupler's rating", "taken as Misumi's CPLCN20 slit coupling: 1N·m, "
+                       "170N·m/rad", "typical", url="https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1124.pdf",
+                       note="assumed (R1 research): the hobby coupler has no published rating; a NEMA 23's holding "
+                            "torque outlasts it: the 25mm class at 2N·m is the safer choice")
+MISUMI_SLIT = Source("Misumi slit couplings, clamping (CPLCN)", "2019 US catalogue p. 1124-1125: L, hub length, "
+                     "rated torque, torsional stiffness, misalignment", "maker",
+                     url="https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1124.pdf")
+MISUMI_OLDHAM = Source("Misumi Oldham couplings, clamping (CPOC)", "2019 US catalogue p. 1114-1115", "maker",
+                       url="https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1114.pdf",
+                       note="'When more than one misalignments are occuring simultaneously, the allowable maximum "
+                            "value of each will be reduced by 1/2'")
+MISUMI_JAW = Source("Misumi jaw couplings, clamping (CPJC)", "2019 US catalogue p. 1118-1119: blue (80A) and red "
+                    "(98A) spiders", "maker", url="https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1118.pdf")
+HUB_ASSUMED = Source("a clamping hub's screw", "at the hub's middle", "typical",
+                     note="assumed: Misumi's Oldham and jaw drawings read give no hub length")
 HAND_TYPICAL = Source("the hand turning a key or a driver", "a Ø20 x 20mm zone beyond its shaft", "typical",
                       note="the D1 spec's Ø20mm; no source on tool-swing room: the reach check is conservative")
 
@@ -321,10 +380,13 @@
 @dataclass(frozen=True, repr=False)
 class CouplerSpec(_BoughtIn):
     """A shaft coupler joining a `d1` and a `d2` shaft: `od` x `length`, its `set_screw`s `set_from_end` from each
-    end. `style` "helical" (the only one with data)."""
+    end (a clamping hub's cap screws, `clamped`). `style` "helical", or (R1, Misumi) "slit", "oldham" or "jaw" (its
+    `spider`); its rated `torque`, its torsional `stiffness` (a torque per radian: N·m/rad), the misalignment it
+    takes, `lateral` and `angular`."""
 
     kind: ClassVar[str] = "coupler"
-    aliases: ClassVar[tuple[str, ...]] = ("coupler", "coupling", "shaft coupler", "flexible coupler", "helical coupler")
+    aliases: ClassVar[tuple[str, ...]] = ("coupler", "coupling", "shaft coupler", "flexible coupler", "helical coupler",
+                                          "slit coupler", "oldham coupler", "jaw coupler")
 
     name: str
     d1: Quantity
@@ -334,39 +396,89 @@
     set_from_end: Quantity
     style: str = "helical"
     set_screw: Bolt = M3
+    torque: Quantity | None = None  # R1: its rated torque
+    stiffness: Quantity | None = None  # R1: torsional, N·m per radian (stored as a torque: per radian)
+    lateral: Quantity | None = None  # R1: the parallel misalignment it takes
+    angular: Quantity | None = None  # R1: the angular misalignment it takes
+    clamped: bool = False  # R1: clamping hubs, their screws cap screws (not set screws)
+    spider: str = ""  # R1: a jaw coupler's spider ("blue", "red")
     source: str = field(default="", compare=False)
 
     @property
     def part(self) -> str:
-        return f"Coupler({self.d1.value:g}*mm, {self.d2.value:g}*mm)"
+        more = "" if self.style == "helical" else f', kind="{self.style}", od={self.od.value:g}*mm' + (
+            f', spider="{self.spider}"' if self.spider else "")
+        return f"Coupler({self.d1.value:g}*mm, {self.d2.value:g}*mm{more})"
 
     def extra(self) -> dict:
-        return {"set_screw": self.set_screw.name, "style": self.style}
+        out = {"set_screw" if not self.clamped else "clamp_screw": self.set_screw.name, "style": self.style}
+        if self.torque is not None:
+            out["rated"] = f"{self.torque}"
+        return out
 
 
 def _coupler(d1: float, d2: float) -> CouplerSpec:
     name = "COUPLER_" + f"{d1:g}X{d2:g}".replace(".", "_")
     source = COUPLER_VENDORS if (d1, d2) == (5, 8) else COUPLER_SAME
     return CouplerSpec(name, *_s((d1, d2), source), *_s((19, 25), source), sourced(4.5 * mm, SET_SCREW_TYPICAL),
-                       set_screw=M4 if 6.35 in (d1, d2) else M3)
+                       set_screw=M4 if 6.35 in (d1, d2) else M3, torque=sourced(1 * N * m, HELICAL_RATED),
+                       stiffness=sourced(170 * N * m, HELICAL_RATED))
 
 
 COUPLER_5X8, COUPLER_5X5, COUPLER_6_35X8 = _coupler(5, 8), _coupler(5, 5), _coupler(6.35, 8)
-COUPLERS = (COUPLER_5X8, COUPLER_5X5, COUPLER_6_35X8)
-
-
-def coupler(d1: Quantity = 5 * mm, d2: Quantity = 8 * mm, kind: str = "helical") -> CouplerSpec:
-    """The helical coupler joining a `d1` and a `d2` shaft (either order)."""
-    if kind != "helical":
-        _refuse("Coupler kind", kind, "helical couplers only (no sourced data for jaw or Oldham couplers; print an "
-                "Oldham coupler)", "a CouplerSpec(...) of your own: Coupler(spec=...)")
-    a = require(d1, "length", "Coupler d1", caller_source()).value
-    b = require(d2, "length", "Coupler d2", caller_source()).value
-    found = next((c for c in COUPLERS if {round(c.d1.value, 6), round(c.d2.value, 6)} == {round(a, 6), round(b, 6)}),
-                 None)
-    if found is None:
-        _refuse("Coupler bores", f"{a:g}x{b:g}mm", "5x8, 5x5 and 6.35x8mm", "a CouplerSpec(...) of your own")
-    return found
+
+
+def _misumi(style, od, length, d1, d2, torque, stiffness, lateral, angular, screw, from_end, source, spider=""):
+    """A Misumi clamping coupling (R1): `from_end` where its clamp screws sit (a slit hub's middle, Misumi's hub
+    length; else the hub's middle assumed), the rest its catalogue's."""
+    tag = {"slit": "SLIT", "oldham": "OLDHAM", "jaw": "JAW"}[style] + f"{od:g}" + (spider[:1].upper() if spider else "")
+    name = f"COUPLER_{tag}_" + f"{d1:g}X{d2:g}".replace(".", "_")
+    at = sourced(from_end * mm, source if style == "slit" else HUB_ASSUMED)
+    return CouplerSpec(name, *_s((d1, d2, od, length), source), at, style, screw,
+                       torque=sourced(torque * N * m, source), stiffness=sourced(stiffness * N * m, source),
+                       lateral=sourced(lateral * mm, source), angular=sourced(angular * deg, source), clamped=True,
+                       spider=spider)
+
+
+#                                    style    od  L   d1    d2  torque stiff lat  ang screw from_end source
+COUPLER_SLIT20_6_35X8 = _misumi("slit", 20, 26, 6.35, 8, 1, 170, 0.10, 2, M2_5, 3.75, MISUMI_SLIT)
+COUPLER_SLIT25_6_35X8 = _misumi("slit", 25, 31, 6.35, 8, 2, 380, 0.15, 2, M3, 4.25, MISUMI_SLIT)
+COUPLER_SLIT25_6_35X10 = _misumi("slit", 25, 31, 6.35, 10, 2, 380, 0.15, 2, M3, 4.25, MISUMI_SLIT)
+COUPLER_SLIT25_8X10 = _misumi("slit", 25, 31, 8, 10, 2, 380, 0.15, 2, M3, 4.25, MISUMI_SLIT)
+COUPLER_OLDHAM20_6_35X8 = _misumi("oldham", 20, 33, 6.35, 8, 1.2, 60, 1.5, 3, M2_5, 5, MISUMI_OLDHAM)
+COUPLER_OLDHAM25_6_35X10 = _misumi("oldham", 25, 39, 6.35, 10, 2, 140, 2.0, 3, M3, 6, MISUMI_OLDHAM)
+COUPLER_JAW20B_6_35X8 = _misumi("jaw", 20, 30, 6.35, 8, 1.8, 16, 0.20, 1, M2_5, 5, MISUMI_JAW, "blue")
+COUPLER_JAW20R_6_35X8 = _misumi("jaw", 20, 30, 6.35, 8, 5, 55, 0.10, 1, M2_5, 5, MISUMI_JAW, "red")
+CLAMPING_COUPLERS = (COUPLER_SLIT20_6_35X8, COUPLER_SLIT25_6_35X8, COUPLER_SLIT25_6_35X10, COUPLER_SLIT25_8X10,
+                     COUPLER_OLDHAM20_6_35X8, COUPLER_OLDHAM25_6_35X10, COUPLER_JAW20B_6_35X8, COUPLER_JAW20R_6_35X8)
+COUPLERS = (COUPLER_5X8, COUPLER_5X5, COUPLER_6_35X8, *CLAMPING_COUPLERS)
+COUPLER_KINDS = ("helical", "slit", "oldham", "jaw")
+
+
+def coupler(d1: Quantity = 5 * mm, d2: Quantity = 8 * mm, kind: str = "helical", od: Quantity | None = None,
+            spider: str | None = None) -> CouplerSpec:
+    """The coupler joining a `d1` and a `d2` shaft (either order): `kind` "helical" (vendor-typical Ø19 x 25), or
+    Misumi's clamping "slit", "oldham" or "jaw" (R1, with their rated torque and stiffness); `od` picks a class (20
+    or 25mm; default the highest rated that has the bores: a NEMA 23 needs the 25mm class's 2N·m), `spider` a jaw
+    coupler's ("blue" or "red", default red, the stiffer)."""
+    source = caller_source()
+    if kind not in COUPLER_KINDS:
+        _refuse("Coupler kind", kind, ", ".join(COUPLER_KINDS) + " couplers", "a CouplerSpec(...) of your own: "
+                "Coupler(spec=...)")
+    a = require(d1, "length", "Coupler d1", source).value
+    b = require(d2, "length", "Coupler d2", source).value
+    size = None if od is None else require(od, "length", "Coupler od", source).value
+    found = [c for c in COUPLERS if c.style == kind and {round(c.d1.value, 6), round(c.d2.value, 6)} ==
+             {round(a, 6), round(b, 6)} and (size is None or abs(c.od.value - size) < 1e-6)
+             and (spider is None or c.spider == spider)]
+    if not found:
+        have = sorted({f"{c.d1.value:g}x{c.d2.value:g}mm" + ("" if c.style == "helical" else f" (od {c.od.value:g})")
+                       for c in COUPLERS if c.style == kind})
+        _refuse(f"Coupler {kind} bores", f"{a:g}x{b:g}mm" + ("" if size is None else f", od {size:g}mm"),
+                f"{kind}: {', '.join(have)}", "a CouplerSpec(...) of your own")
+    if kind == "jaw" and spider is None:
+        found = [c for c in found if c.spider == "red"] or found
+    return max(found, key=lambda c: c.torque.value if c.torque is not None else 0.0)
 
 
 # --- lead screws and their nuts --------------------------------------------------------------------------------------

--- a/src/aicad/parts/motors.py
+++ b/src/aicad/parts/motors.py
@@ -82,15 +82,17 @@
     from the bottom, d2 from the top. Ports `end_a`/`end_b` (its end faces), `seat_a`/`seat_b` (where each shaft's
     tip sits, 0.5mm either side of the middle: `joint(self.motor.shaft_tip, self.coupler.seat_a)`), `set_a`/`set_b`
     (the set screws' sockets on its side, n +x, hardware an M3 set screw, ISO 4026's 1.5mm key; M4 with a 6.35mm
-    bore: `reach(self.coupler.set_a)`)."""
+    bore: `reach(self.coupler.set_a)`). R1: Misumi's clamping slit, Oldham and jaw couplings with their rated torque
+    and stiffness, `Coupler(6.35*mm, 8*mm, kind="slit")` (the 25mm class, 2N·m; `od=20*mm` the 20mm's 1N·m), their
+    `set_a`/`set_b` the clamp screws (cap screws, M2.5 or M3)."""
 
     process = "none"
     material = "aluminium_6061"
     spec: CouplerSpec = coupler()
 
-    def __init__(self, d1=None, d2=None, kind="helical", **params):
-        if d1 is not None or d2 is not None or kind != "helical":
-            params["spec"] = coupler(5 * mm if d1 is None else d1, 8 * mm if d2 is None else d2, kind)
+    def __init__(self, d1=None, d2=None, kind="helical", od=None, spider=None, **params):
+        if d1 is not None or d2 is not None or kind != "helical" or od is not None or spider is not None:
+            params["spec"] = coupler(5 * mm if d1 is None else d1, 8 * mm if d2 is None else d2, kind, od, spider)
         super().__init__(**params)
 
     def build(self):
@@ -110,6 +112,8 @@
         self.port("end_b", self.end_b_frame)
         self.port("seat_a", self.seat_a_frame)
         self.port("seat_b", self.seat_b_frame)
-        self.port("set_a", self.set_a_frame, hardware=set_screw(s.set_screw))  # a grub screw: ISO 4026's key
-        self.port("set_b", self.set_b_frame, hardware=set_screw(s.set_screw))
+        # a grub screw (ISO 4026's key), or a clamping hub's cap screw (R1: DIN 912's key)
+        screw = s.set_screw if s.clamped else set_screw(s.set_screw)
+        self.port("set_a", self.set_a_frame, hardware=screw)
+        self.port("set_b", self.set_b_frame, hardware=screw)
 
```

  and in `data.py`'s `__all__`, after `"COUPLER_6_35X8",`, add `"COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8", "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10", "COUPLER_OLDHAM_20_6_35X8", "COUPLER_OLDHAM_25_6_35X10", "COUPLER_JAW_20B_6_35X8", "COUPLER_JAW_20R_6_35X8",` (`ITEMS` already takes `*COUPLERS`, which now holds them).

- [ ] **Step 6: The package and the catalog.** `src/aicad/parts/__init__.py`: after `from aicad.parts.drive_data import *  # noqa: F403 (G2b: the drive's data, sourced)` add

```python
from aicad.parts import screw_data  # R1: the ball-screw drive's data
from aicad.parts.screw_data import *  # noqa: F403
```

  after `from aicad.parts.data import (ITEMS, ...)` add `from aicad.parts.ballscrews import BallNut, BallScrew, EndSupport`; at the head of `__all__` add

```python
    "BallNut", "BallScrew", "EndSupport", "screw_data", *screw_data.__all__,
    "COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8", "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10",
    "COUPLER_OLDHAM_20_6_35X8", "COUPLER_OLDHAM_25_6_35X10", "COUPLER_JAW_20B_6_35X8", "COUPLER_JAW_20R_6_35X8",
```

  `src/aicad/catalog/__init__.py`, `all_items()`: add `from aicad.parts.screw_data import ITEMS as SCREWS` and return `[*ITEMS, *BOUGHT_IN, *DRIVES, *SCREWS]` (its docstring: "...; `aicad.parts.screw_data.ITEMS`, R1").

- [ ] **Step 7: The pins.**
  - `tests/parts/test_data.py:44`: `(lambda: data.coupler(5 * mm, 8 * mm, kind="jaw"), "helical"),` becomes `(lambda: data.coupler(5 * mm, 8 * mm, kind="disc"), "helical, slit, oldham, jaw"),  # R1: Misumi's kinds`.
  - `tests/test_catalog.py`: the import `from aicad.parts import T8, TR8X2, TR8X8` becomes

```python
from aicad.parts import (BF10, BF12, BF15, BK10, BK12, BK15, FF10, FF12, FF15, FK10, FK12, FK15, NUT_1204, NUT_1605,
                         NUT_1610, NUT_2005, SFU1204, SFU1605, SFU1610, SFU2005, T8, TR8X2, TR8X8)
```

    and the `"nut"` and `"screw"` rows of `test_lookup_finds_items_by_their_aliases` become

```python
    # D1: and the lead screw's flange nut; R1 Task 2: and the ball nuts
    ("nut", [M2, M2_5, M3, M4, M5, M6, UNC6_32, UNC1_4_20, UNC3_8_16, T8, NUT_1204, NUT_1605, NUT_1610, NUT_2005]),
    # M2e Task 9: and wood screws; D1: and the lead screws and their nut (not the screwdrivers: whole words); R1 Task 2:
    # and the ball screws, their nuts and their support units
    ("screw", [M2, M2_5, M3, M4, M5, M6, UNC6_32, UNC1_4_20, UNC3_8_16, *WOOD_SCREWS, TR8X2, TR8X8, T8, SFU1204,
               SFU1605, SFU1610, SFU2005, NUT_1204, NUT_1605, NUT_1610, NUT_2005, BK10, BK12, BK15, BF10, BF12, BF15,
               FK10, FK12, FK15, FF10, FF12, FF15]),
```

  - `tests/holes/test_catalog.py:99`: the `lookup("shaft")` list gains Misumi's couplers after `"COUPLER_6_35X8"`:

```python
    # R1 Task 2: and Misumi's clamping couplers
    assert [i.name for i in lookup("shaft")] == ["D_SHAFT_6", "SHAFT_1_4", "COUPLER_5X8", "COUPLER_5X5",
                                                 "COUPLER_6_35X8", "COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8",
                                                 "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10",
                                                 "COUPLER_OLDHAM_20_6_35X8", "COUPLER_OLDHAM_25_6_35X10",
                                                 "COUPLER_JAW_20B_6_35X8", "COUPLER_JAW_20R_6_35X8", "ROD8", "ROD10",
                                                 "ROD12", "SK8", "SK10", "SK12"]
```

  - `tests/cards/test_wood_screws.py:547`: the kinds `"nut"` finds gain `"ball_nut"`:

```python
    # D1: "nut" also finds the lead screw's flange nut (aicad.parts); no wood screw or insert is a nut; R1: and the
    # ball nuts
    assert all(s.kind in ("bolt", "flange_nut", "ball_nut") for s in lookup("nut"))
    assert all(s.kind == "bolt" for s in lookup("bolt"))
```

- [ ] **Step 8: Run the tests.**

Run: `uv run pytest tests/parts/test_r1_ballscrews.py tests/parts/test_data.py tests/parts/test_bodies.py tests/parts/test_catalog.py tests/test_catalog.py tests/holes/test_catalog.py tests/cards/test_wood_screws.py tests/reach/test_reach.py tests/mech/test_lead_screw.py tests/test_meta.py -q`
Expected: PASS.

- [ ] **Step 9: Commit.**

```bash
git add src/aicad/parts/screw_data.py src/aicad/parts/ballscrews.py src/aicad/parts/data.py src/aicad/parts/motors.py \
  src/aicad/parts/__init__.py src/aicad/catalog/__init__.py tests/parts/test_r1_ballscrews.py tests/parts/test_data.py \
  tests/test_catalog.py tests/holes/test_catalog.py tests/cards/test_wood_screws.py
git commit -m "R1 Task 2: ball screws, DIN 69051 nuts, THK's BK/BF/FK/FF support units and Misumi's couplers, sourced

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 3: Rails and blocks with HIWIN's ratings (model: haiku)

**Files:**
- Modify: `src/aicad/parts/data.py` (`HIWIN_RATINGS`, `HIWIN_HG`, `HIWIN_RAIL_MASS`; `RailSpec.mass_per_m`, `_rail`, MGN15, HGR15, HGR20; `CarriageSpec`'s ratings, `stiffness()`, `_BLOCKS` with each block's tap, `_RATINGS`, `_block`; `__all__`), `src/aicad/parts/__init__.py` (`__all__`).
- Create: `tests/parts/test_r1_rails.py`.
- Edit (pin, R1: the rails it lists): `tests/parts/test_data.py:47`.
- Run also: `tests/parts/test_data.py`, `tests/parts/test_bodies.py`, `tests/parts/test_catalog.py`, `tests/test_catalog.py`, `tests/mech/test_sizing.py`.

**Interfaces:**
- *Consumes:* Task 1's stated holes (the rails' `clearance(s.screw, d=, cbore=)`).
- *Produces:* the Names table's rail and block names. Task 8 reads `CarriageSpec.rail` for each block's seal drag; R2 will read `CarriageSpec.stiffness(preload)`.

Decision 11 holds the why.

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_r1_rails.py`:

```python
"""Rails and their blocks with HIWIN's ratings (R1 spec §2): MGN9 and MGN12 gain C, C0, the static moments, the
radial rigidity by preload class and the mass; MGN15 and HGR15/20 are new, each with its screw and its holes."""
import pytest

from aicad import M3, M4, M5, M6, N, g, m, mm
from aicad.parts import Carriage, PartError, Rail, data


@pytest.mark.parametrize("name, c, c0, mx, my, z0, mass", [
    ("MGN9C", 1.86, 2.55, 11.8, 7.4, 37, 20),
    ("MGN12H", 3.72, 5.88, 38.2, 36.3, 63, 50),
    ("MGN15H", 6.37, 9.11, 73.5, 57.8, 87, 90),
    ("HGH15CA", 14.7, 23.47, 120, 100, 196, 180),
    ("HGW20CC", 27.1, 36.68, 270, 200, 232, 400),
])
def test_the_blocks_carry_hiwins_ratings(name, c, c0, mx, my, z0, mass):
    s = data.carriage(name)
    assert s.c.value == pytest.approx(c * 1000) and s.c0.value == pytest.approx(c0 * 1000)
    assert s.m0x.to(N * m) == pytest.approx(mx) and s.m0y.to(N * m) == pytest.approx(my) and s.m0z == s.m0y
    assert s.stiffness("Z0").value == pytest.approx(z0 * 1000) and s.mass.value == pytest.approx(mass)
    assert s.c.source.kind == "maker" and "HIWIN" in s.c.source.title


def test_a_preload_class_it_is_not_sold_in_is_refused():
    with pytest.raises(PartError) as exc:
        data.MGN12H.stiffness("ZA")
    assert "classes Z0, Z1" in exc.value.message, exc.value.message
    assert data.HGH15CA.stiffness("ZB").value == pytest.approx(483 * 1000)


@pytest.mark.parametrize("name, screw, kg_m", [("MGN9", M3, 0.38), ("MGN12", M3, 0.65), ("MGN15", M3, 1.06),
                                               ("HGR15", M4, 1.45), ("HGR20", M5, 2.21)])
def test_the_rails_screw_and_mass(name, screw, kg_m):
    s = data.rail(name)
    assert s.screw is screw and s.mass_per_m.value == pytest.approx(kg_m * 1000)  # g per m
    holes = Rail(name, 240 * mm).record().holes
    assert holes.spec.fit == "stated" and holes.spec.item is screw and holes.spec.bore_d == s.hole_d


@pytest.mark.parametrize("name, tap", [("MGN15C", M3), ("HGH15CA", M4), ("HGH20CA", M5), ("HGW15CC", M5),
                                       ("HGW20CC", M6)])
def test_the_new_blocks_build_on_their_rails(name, tap):
    s = data.carriage(name)
    assert s.tap is tap
    from aicad import evaluate
    from aicad.kernel.faces import bounds

    x0, y0, z0, x1, y1, z1 = bounds(evaluate(Carriage(name)).shape)
    assert z1 == pytest.approx(s.height.value, abs=1e-6) and (y1 - y0) == pytest.approx(s.width.value, abs=1e-6)
```

- [ ] **Step 2: Run them, see them fail.**

Run: `uv run pytest tests/parts/test_r1_rails.py -q`
Expected: FAIL (`'CarriageSpec' object has no attribute 'c'`, `unknown Carriage MGN15H`).

- [ ] **Step 3: Implement.** In `src/aicad/parts/data.py` the imports gain `M6` (`from aicad.catalog import M2_5, M3, M4, M5, M6, Bearing, Bolt`) and `g` (`from aicad.core.units import N, Quantity, deg, g, m, mm, require, value_text`); apply:

```diff
--- a/src/aicad/parts/data.py
+++ b/src/aicad/parts/data.py
@@ -71,6 +71,16 @@
                 url="https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0073.pdf")
 HIWIN = Source("HIWIN MGN/MGW catalog (GW-11-5-EN-2207-K)", "tables 3.79 and 3.81", "maker",
                url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf")
+HIWIN_RATINGS = Source("HIWIN MGN/MGW catalog (GW-11-5-EN-2207-K)", "table 3.76 (C over 50km, C0, M0X/M0Y/M0Z), "
+                       "table 3.77 (radial rigidity Z0, Z1), table 3.79 (masses)", "maker",
+                       url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf",
+                       note="resellers drift from Hiwin (one lists the MGN12H at 4.27kN): Hiwin's are the values; "
+                            "an unbranded rail is not Hiwin's (its play, its preload, its ratings unverified)")
+HIWIN_HG = Source("HIWIN HG/QH catalog (GW-11-6-EN-2302-K)", "tables 3.4 (ratings), 3.5 (rigidity Z0, ZA, ZB), 3.6 "
+                  "and 3.8 (HGH, HGW blocks), 3.9 (HGR rails)", "maker",
+                  url="https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf")
+HIWIN_RAIL_MASS = Source("HIWIN MGN/MGW and HG catalogs", "rail mass per metre (tables 3.81, 3.9)", "maker",
+                         url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf")
 NSK = Source("NSK miniature ball bearings (E126h)", "the abutment and fillet dimensions", "maker",
              url="https://www.nsk.com/content/dam/nsk/common/catalogs/ctrgPdf/bearings/e126h.pdf")
 NTN = Source("NTN 608 (MROSupply's listing quoting NTN)", "da max 12.2mm", "public",
@@ -638,12 +750,13 @@
 
 @dataclass(frozen=True, repr=False)
 class RailSpec(_BoughtIn):
-    """A miniature linear rail: `width` x `height`; `hole_d` holes, counterbored `cbore_d` x `cbore_h`, `pitch`
-    apart, the first at least `end_min` and at most `end_max` from an end (the research's "standard end distance" 30
-    and 35 is larger than both, so it is not carried)."""
+    """A linear rail (HIWIN MGN, or R1's HGR): `width` x `height`; `hole_d` holes, counterbored `cbore_d` x
+    `cbore_h`, `pitch` apart, the first at least `end_min` and at most `end_max` from an end (the research's "standard
+    end distance" 30 and 35 is larger than both, so it is not carried); `screw` its thread (the rail table's; its
+    length is `screw_fits`' to choose by engagement: HIWIN prints M3x10 and M3x8 for an MGN12), `mass_per_m`."""
 
     kind: ClassVar[str] = "rail"
-    aliases: ClassVar[tuple[str, ...]] = ("rail", "linear rail", "linear guide", "mgn")
+    aliases: ClassVar[tuple[str, ...]] = ("rail", "linear rail", "linear guide", "mgn", "hgr", "profile rail")
 
     name: str
     width: Quantity
@@ -655,6 +768,7 @@
     end_min: Quantity
     end_max: Quantity
     screw: Bolt = M3
+    mass_per_m: Quantity | None = None  # R1: HIWIN's kg/m
     source: str = field(default="", compare=False)
 
     @property
@@ -672,9 +786,16 @@
         return [Quantity(round(first + k * p, 9), "length") for k in range(n)]
 
 
-RAILS = {"MGN9": RailSpec("MGN9", *_s((9, 6.5, 6.0, 3.5, 3.5, 20, 5, 15), HIWIN)),
-         "MGN12": RailSpec("MGN12", *_s((12, 8, 6.0, 4.5, 3.5, 25, 5, 20), HIWIN))}
-MGN9, MGN12 = RAILS.values()
+def _rail(name, values, source, screw, kg_m) -> RailSpec:
+    return RailSpec(name, *_s(values, source), screw=screw, mass_per_m=sourced(kg_m * 1000 * g / m, HIWIN_RAIL_MASS))
+
+
+RAILS = {"MGN9": _rail("MGN9", (9, 6.5, 6.0, 3.5, 3.5, 20, 5, 15), HIWIN, M3, 0.38),
+         "MGN12": _rail("MGN12", (12, 8, 6.0, 4.5, 3.5, 25, 5, 20), HIWIN, M3, 0.65),
+         "MGN15": _rail("MGN15", (15, 10, 6.0, 4.5, 3.5, 40, 6, 34), HIWIN, M3, 1.06),
+         "HGR15": _rail("HGR15", (15, 15, 7.5, 5.3, 4.5, 60, 6, 54), HIWIN_HG, M4, 1.45),
+         "HGR20": _rail("HGR20", (20, 17.5, 9.5, 8.5, 6.0, 60, 7, 53), HIWIN_HG, M5, 2.21)}
+MGN9, MGN12, MGN15, HGR15, HGR20 = RAILS.values()
 
 
 def rail(name: str = "MGN12") -> RailSpec:
@@ -704,6 +825,15 @@
     length: Quantity
     tap_depth: Quantity
     tap: Bolt = M3
+    # R1: its ratings (HIWIN, C over 50km), its static moments (roll M0X, pitch M0Y, yaw M0Z), its radial rigidity by
+    # preload class ((class, N/µm as N/mm), ...: Z0 and Z1 on an MGN, Z0, ZA and ZB on an HG), its mass
+    c: Quantity | None = None
+    c0: Quantity | None = None
+    m0x: Quantity | None = None
+    m0y: Quantity | None = None
+    m0z: Quantity | None = None
+    rigidity: tuple = field(default=(), compare=False)
+    mass: Quantity | None = None
     source: str = field(default="", compare=False)
 
     @property
@@ -711,15 +841,57 @@
         return f'Carriage("{self.name}")'
 
     def extra(self) -> dict:
-        return {"tap": self.tap.name}
-
-
-_BLOCKS = {"MGN9C": ("MGN9", (10, 2.0, 5.5, 20, 15, 10, 18.9, 28.9, 3)),
-           "MGN9H": ("MGN9", (10, 2.0, 5.5, 20, 15, 16, 29.9, 39.9, 3)),
-           "MGN12C": ("MGN12", (13, 3.0, 7.5, 27, 20, 15, 21.7, 34.7, 3.5)),
-           "MGN12H": ("MGN12", (13, 3.0, 7.5, 27, 20, 20, 32.4, 45.4, 3.5))}
-CARRIAGES = {n: CarriageSpec(n, r, *_s(v, HIWIN)) for n, (r, v) in _BLOCKS.items()}
-MGN9C, MGN9H, MGN12C, MGN12H = CARRIAGES.values()
+        out = {"tap": self.tap.name}
+        if self.c is not None:
+            out["rigidity"] = ", ".join(f"{cls} {k.value / 1000:g}N/µm" for cls, k in self.rigidity)
+        return out
+
+    def stiffness(self, preload: str = "Z0") -> Quantity:
+        """Its radial rigidity at preload class `preload` (HIWIN publishes radial only: lateral and reverse-radial
+        taken equal, unverified)."""
+        found = dict(self.rigidity).get(preload)
+        if found is None:
+            _refuse(f"Carriage({self.name}) preload", preload, "classes " + ", ".join(c for c, _ in self.rigidity),
+                    "a class it is sold in (Z0 on an unmachined face: its allowances are the loosest)")
+        return found
+
+
+_BLOCKS = {"MGN9C": ("MGN9", (10, 2.0, 5.5, 20, 15, 10, 18.9, 28.9, 3), M3),
+           "MGN9H": ("MGN9", (10, 2.0, 5.5, 20, 15, 16, 29.9, 39.9, 3), M3),
+           "MGN12C": ("MGN12", (13, 3.0, 7.5, 27, 20, 15, 21.7, 34.7, 3.5), M3),
+           "MGN12H": ("MGN12", (13, 3.0, 7.5, 27, 20, 20, 32.4, 45.4, 3.5), M3),
+           "MGN15C": ("MGN15", (16, 4.0, 8.5, 32, 25, 20, 26.7, 42.1, 4), M3),
+           "MGN15H": ("MGN15", (16, 4.0, 8.5, 32, 25, 25, 43.4, 58.8, 4), M3),
+           "HGH15CA": ("HGR15", (28, 4.3, 9.5, 34, 26, 26, 39.4, 61.4, 5), M4),
+           "HGH20CA": ("HGR20", (30, 4.6, 12.0, 44, 32, 36, 50.5, 77.5, 6), M5),
+           "HGW15CC": ("HGR15", (24, 4.3, 16.0, 47, 38, 30, 39.4, 61.4, 7.0), M5),
+           "HGW20CC": ("HGR20", (30, 4.6, 21.5, 63, 53, 40, 50.5, 77.5, 9.5), M6)}
+# C (kN, 50km), C0 (kN), M0X, M0Y = M0Z (N·m), rigidity by class (N/µm), mass (kg): HIWIN tables 3.76/3.77, 3.4/3.5
+_RATINGS = {"MGN9C": (1.86, 2.55, 11.8, 7.4, (("Z0", 37), ("Z1", 48)), 0.020),
+            "MGN9H": (2.55, 4.02, 19.6, 18.6, (("Z0", 56), ("Z1", 73)), 0.030),
+            "MGN12C": (2.84, 3.92, 25.5, 13.7, (("Z0", 44), ("Z1", 56)), 0.030),
+            "MGN12H": (3.72, 5.88, 38.2, 36.3, (("Z0", 63), ("Z1", 81)), 0.050),
+            "MGN15C": (4.61, 5.59, 45.1, 21.6, (("Z0", 57), ("Z1", 74)), 0.060),
+            "MGN15H": (6.37, 9.11, 73.5, 57.8, (("Z0", 87), ("Z1", 113)), 0.090),
+            "HGH15CA": (14.7, 23.47, 120, 100, (("Z0", 196), ("ZA", 365), ("ZB", 483)), 0.18),
+            "HGH20CA": (27.1, 36.68, 270, 200, (("Z0", 232), ("ZA", 460), ("ZB", 678)), 0.30),
+            "HGW15CC": (14.7, 23.47, 120, 100, (("Z0", 196), ("ZA", 365), ("ZB", 483)), 0.17),
+            "HGW20CC": (27.1, 36.68, 270, 200, (("Z0", 232), ("ZA", 460), ("ZB", 678)), 0.40)}
+
+
+def _block(name, rail_name, values, tap) -> CarriageSpec:
+    hg = rail_name.startswith("HG")
+    dims, ratings = (HIWIN_HG, HIWIN_HG) if hg else (HIWIN, HIWIN_RATINGS)
+    c, c0, mx, my, k, kg = _RATINGS[name]
+    return CarriageSpec(name, rail_name, *_s(values, dims), tap, sourced(c * 1000 * N, ratings),
+                        sourced(c0 * 1000 * N, ratings), sourced(mx * N * m, ratings), sourced(my * N * m, ratings),
+                        sourced(my * N * m, ratings),
+                        tuple((cls, sourced(Quantity(v * 1000, "stiffness"), ratings)) for cls, v in k),
+                        sourced(kg * 1000 * g, ratings))
+
+
+CARRIAGES = {n: _block(n, r, v, tap) for n, (r, v, tap) in _BLOCKS.items()}
+MGN9C, MGN9H, MGN12C, MGN12H, MGN15C, MGN15H, HGH15CA, HGH20CA, HGW15CC, HGW20CC = CARRIAGES.values()
 
 
 def carriage(name: str = "MGN12C") -> CarriageSpec:
```

  `__all__` (data.py's, and the package's in `src/aicad/parts/__init__.py`): after `"MGN9H",` add `"MGN15", "MGN15C", "MGN15H", "HGR15", "HGR20", "HGH15CA", "HGH20CA", "HGW15CC", "HGW20CC",` (`ITEMS` already takes `*RAILS.values()` and `*CARRIAGES.values()`).

- [ ] **Step 4: The pin.** `tests/parts/test_data.py:47`: `(lambda: data.rail("MGN15"), "MGN9, MGN12"),` becomes `(lambda: data.rail("MGN20"), "MGN9, MGN12, MGN15, HGR15, HGR20"),  # R1: MGN15 and HGR are aicad's`.

- [ ] **Step 5: Run the tests.**

Run: `uv run pytest tests/parts/test_r1_rails.py tests/parts/test_data.py tests/parts/test_bodies.py tests/parts/test_catalog.py tests/test_catalog.py tests/mech/test_sizing.py -q`
Expected: PASS.

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/parts/data.py src/aicad/parts/__init__.py tests/parts/test_r1_rails.py tests/parts/test_data.py
git commit -m "R1 Task 3: rails and blocks with HIWIN's ratings, rigidity by preload and mass; MGN15, HGR15, HGR20

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 4: Spindles, collets, cutters and the tool tip (model: sonnet)

**Files:**
- Create: `src/aicad/parts/tool_data.py`, `src/aicad/parts/tools.py`.
- Modify: `src/aicad/core/units.py` (the `"power"` dimension, `W`, its example), `src/aicad/__init__.py` (`W` in `_LAZY` and `__all__`), `src/aicad/process.py` (the heads' effective densities), `src/aicad/parts/__init__.py`, `src/aicad/catalog/__init__.py` (`all_items`).
- Create: `tests/parts/test_r1_tools.py`.
- Edit (pin, R1: the heads' materials, a pre-ratified registry edit): `tests/test_process.py:151`.
- Run also: `tests/test_process.py`, `tests/test_catalog.py`, `tests/parts/test_catalog.py`, `tests/test_message_values.py`, `tests/test_meta.py`, `tests/core/test_g2b_units.py`.

**Interfaces:**
- *Consumes:* `parts.data._BoughtIn`, `_refuse`, `_plain`, `PartError`.
- *Produces:* `aicad.parts.tool_data` (`ColletSpec`, `EndMillSpec`, `ToolSpec`, the collets, cutters and heads, `collet`, `end_mill`, `spindle`, `stickout`); `aicad.parts.Spindle` (ports `clamp`, `nut`, `top`), `aicad.parts.EndMill` (ports `tip`, `nut`, `top`; `.stickout`); `aicad.W`. Task 7 reads `EndMillSpec.d`, `.flutes` and `ToolSpec.power_out`, `.rpm_max`; Task 9 reads an `EndMill`'s `tip` port (`allow=`, `covers`).

Decisions 12 to 14 hold the why; Measured 4 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_r1_tools.py`:

```python
"""Spindles, collets and cutters, and the tool tip (R1 spec §2, §4): the stickout a collet's hold leaves, an 8mm shank
refused by an ER11, a nose no maker publishes as a parameter, the Kress's drawn nose, each head weighing its catalogue
mass, the tip where a head assembly puts it; the power unit."""
import pytest

from aicad import W, Assembly, build, evaluate, joint, mm
from aicad.core.units import N, Quantity, m, s
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import bounds, volume_props
from aicad.parts import EndMill, PartError, Spindle, tool_data as td
from aicad.process import MATERIALS


@pytest.mark.parametrize("cutter, holder, out", [
    ("C3D_201", "ER11", 45.5),  # 63.5 overall, held 18 (the ER11's length): 45.5 out
    ("C3D_102", "ER11", 20.1),  # 38.1 overall, held 18
    ("C3D_211", "ER16", 47.5),  # 75 overall, held 27.5
])
def test_the_stickout_is_overall_less_what_the_collet_holds(cutter, holder, out):
    assert td.stickout(td.end_mill(cutter), td.collet(holder)).value == pytest.approx(out, abs=0.01)
    assert EndMill(cutter, collet=holder).stickout.value == pytest.approx(out, abs=0.01)


def test_a_router_collet_holds_bosch_s_least_insertion():
    assert td.stickout(td.C3D_201, td.ROUTER_1_4).value == pytest.approx(63.5 - 20)
    assert td.ROUTER_1_4.insert_min.source is td.BOSCH_INSERT


def test_an_8mm_shank_in_an_er11_is_refused_naming_collets_that_hold_it():
    with pytest.raises(PartError) as exc:
        EndMill("C3D_211", collet="ER11").record()
    assert "its 8mm shank is outside the ER11's 0.5mm to 7mm" in exc.value.message, exc.value.message
    assert "an ER16 or ER20" in exc.value.message and 'collet="C3D_ER11_8"' in exc.value.message
    assert EndMill("C3D_211", collet="C3D_ER11_8").stickout.value == pytest.approx(75 - 18)


def test_a_nose_no_maker_publishes_is_a_parameter():
    with pytest.raises(PartError) as exc:
        Spindle("DC52_500W").record()
    assert 'Spindle("DC52_500W") needs nose=' in exc.value.message and "measure yours" in exc.value.message
    assert td.KRESS_800.nose.value == pytest.approx(27.7) and td.KRESS_800.nose.source is td.KRESS
    assert Spindle("KRESS_800").record() is not None  # its own, from the drawing


@pytest.mark.parametrize("name", list(td.SPINDLES))
def test_each_head_weighs_its_catalogue_mass(name):
    """Its body at its effective density weighs the catalogue's mass (the nose, a parameter, adds a little)."""
    spec = td.spindle(name)
    part = Spindle(name, nose=45 * mm) if spec.nose is None else Spindle(name)
    body = evaluate(part).body.shape
    grams = volume_props(body).Mass() / 1000 * MATERIALS[part.material]
    assert grams == pytest.approx(spec.mass.value, rel=0.05), (grams, spec.mass)


class Head(Assembly):
    def build(self):
        self.spindle = Spindle("DC52_500W", nose=45 * mm)
        self.cutter = EndMill("C3D_201", collet="ERM11")
        joint(self.spindle.nut, self.cutter.nut)


def test_the_tip_is_the_nut_face_less_the_stickout():
    result = build(Head())
    assert result.ok
    tip = port_frame(result.built.children["cutter"], result.built.part.cutter.tip)
    assert tip.origin == pytest.approx((0.0, 0.0, -45 - 45.5), abs=1e-6) and tip.n == pytest.approx((0, 0, -1))


def test_the_spindle_data_names_its_power_and_speed():
    s52 = td.DC52_500W
    assert (s52.power_in, s52.power_out) == (500 * W, 190 * W) and s52.collet == "ERM11"
    assert s52.power_out.source.kind == "typical"  # derived from the stall torque and free speed
    assert td.VFD80_2200W.collet == "ER20" and td.MAKITA_RT0701C.clamp_d.value == pytest.approx(65)


def test_the_watt_is_a_newton_metre_per_second():
    assert (500 * W).to(N * m / s) == pytest.approx(500) and str(500 * W) == "500W"
    assert isinstance(2 * N * 3 * m / s, Quantity) and str(2 * N * 3 * m / s) == "6W"
```

- [ ] **Step 2: Run them, see them fail.**

Run: `uv run pytest tests/parts/test_r1_tools.py -q`
Expected: FAIL (`cannot import name 'W' from 'aicad'`).

- [ ] **Step 3: The power unit.** `src/aicad/core/units.py`: in `_DIMS`, after `"angular speed"`, add `"power": ((2, 1, -3, 0), 1e9, "W", "W"),  # R1: 1 W = 1 N·m/s = 1e9 g·mm²/s³ (a spindle's)`; after `Hz = Quantity(1.0, "frequency")` add `W = Quantity(1.0, "power")  # R1`; in `_EXAMPLE` add `"power": "500*W"`. `src/aicad/__init__.py`: `"W"` joins the `aicad.core.units` names in `_LAZY` and `__all__` (after `"screw_fits"` in `__all__`, as the prototype had it; the list is not sorted there).

- [ ] **Step 4: The data.** `src/aicad/parts/tool_data.py` (every number from `spindles_and_tools.md`, each on its Source):

```python
"""A router's cutting head, bought in (R1 spec §2): spindles and trim routers (`ToolSpec`: the clamp band's diameter,
the body, the nose from the band to the collet nut's face (a parameter where no maker publishes it), mass, input and
shaft power, speed range, runout), ER collets and their nuts (REGO-FIX), and hobby end mills (Carbide 3D). The tip
sits at the nut's face less the cutter's stickout: its overall length less what the collet holds.

The numbers come from docs/superpowers/research/research_notes/Router drive parts and tool tip/spindles_and_tools.md
(retrieved 2026-10-12).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.core.units import Quantity, W, g, inch, mm, rpm
from aicad.parts.data import _BoughtIn, _refuse

# --- sources --------------------------------------------------------------------------------------------------------

REGO_FIX = Source("REGO-FIX ER System catalogue (COL1125)", "clamping ranges, Hi-Q/ER and ERM nuts (OD x length, "
                  "thread), concentricity", "maker",
                  url="https://www.productivity.com/wp-content/uploads/2020/04/Rego-Fix-_ER_System-3-25-20-Interactive.pdf")
KENNAMETAL = Source("Kennametal ER collets (DIN 6499)", "overall length: ER11 18, ER16 27.5, ER20 31.5mm", "typical",
                    url="https://kennametal.com/hu/en/products/p.er-standard-collets-metric.1025778.html",
                    note="a search snippet: the page is rendered by script")
C3D_COLLET = Source("Carbide 3D ER-11 collet and nut", "an 8mm ER11 collet", "typical",
                    url="https://shop.carbide3d.com/products/er-11-collet-and-nut",
                    note="REGO-FIX's ER11 range ends at 7.0mm: a DIN ER11 refuses an 8mm shank")
BOSCH_INSERT = Source("Bosch GOF 20-12 manual", "'The shank of the router bit must be immersed at least 20 mm into "
                      "the collet'", "maker",
                      url="https://www.bosch-pt.com.ph/manuals/professional/ph/en/online-manual/200638923/en-GB/"
                          "4541528459.html",
                      note="a trim router's collet depth is unpublished: the least insertion a maker allows")
C3D_CUTTERS = Source("Carbide 3D cutters (#102, #201, #205E, #251, #274Z, #278Z, #211)", "shank, cut diameter, "
                     "cutting length, overall length, flutes", "typical",
                     url="https://shop.carbide3d.com/products/201-25-end-mill-cutter",
                     note="a vendor's spec tables, in inches")
MAKITA = Source("Makita RT0701C manual and product page", "10,000 to 30,000/min, 1.8kg, 710W input (RT0700C), 1/4 "
                "and 3/8in collets", "maker",
                url="https://cdn.makitatools.com/apps/cms/doc/prod/RT0/647d7eb3-3b81-48d3-b5c1-3ae0fe4e121d_RT0701C_IM.pdf")
MAKITA_CLAMP = Source("Carbide 3D's 65mm router mount and bushing", "'a 65mm diameter body'", "typical",
                      url="https://shop.carbide3d.com/products/shapeoko-3-router-bushing",
                      note="a vendor's; one forum post reads 66mm")
DEWALT = Source("DeWalt DWP611 manual", "16,000 to 27,000rpm, 7A, a 1/4in collet; insert the bit fully, back it out "
                "1.6mm", "maker",
                url="https://assets.dewalt.com/GLOBALBOM/QU/DWP611/1/Instruction_Manual/EN/N336740_DWP611.pdf")
DEWALT_TYPICAL = Source("the DWP611's clamp and mass", "69mm nominal (68 to 68.75 measured, 71 in one Sienci FAQ); "
                        "1.86 to 2.09kg (retail listings)", "typical",
                        url="https://forum.onefinitycnc.com/t/router-diameter/22758",
                        note="DeWalt publishes neither: the heavier mass is the value (the Z's load)")
KRESS = Source("DamenCNC drawing 3246, AMB (Kress) 800 FME-Q", "Ø43 -0.02/-0.15 over a 24mm collar; the collet nut's "
               "face 27.7mm ahead of it (280 - 252.3); 1.4kg; 800W in, 420W out; 10,000 to 29,000rpm", "maker",
               url="https://www.damencnc.com/userdata/file/3246-3_AMB_%28Kress%29_800_FME-Q_%28230VAC%29_2D_Dimensions.pdf")
DC52 = Source("52mm 500W ER11 DC spindles (TwoTrees, VXB listings)", "Ø52, about 200mm with its fan, 1.4kg, 12,000rpm "
              "at 48V, 0.6N·m peak, runout 0.01 to 0.05mm", "typical",
              url="https://grobotronics.com/twotrees-500w-high-speed-spindle-motor-kit.html",
              note="generic; its 500W is input: shaft power about T_stall·ω0/4 = 190W (derived)")
VFD65 = Source("65mm 1.5kW air-cooled ER11 VFD spindle (VXB listing)", "Ø65 x 195mm, about 3.0kg, 24,000rpm",
               "typical", url="https://vxb.com/products/15kw-er11-air-cooled-spindle-motor-65mm-shaft-110v")
VFD80 = Source("80mm 2.2kW water-cooled ER20 spindle (RatRig; Sienci's ER20-A nut)", "Ø80 x 213mm (the nut not "
               "counted), 5.3kg, 2.2kW, 24,000rpm, runout 0.01mm; ER20-A nut M25x1.5", "typical",
               url="https://ratrig.com/products/spindle-kit-80mm-2-2kw-spindle-with-huanyang-vfd-collet-set-water-cooled",
               note="vendors' data; Sienci's is 5.4kg: the heavier is the value")
NOSE_ASSUMED = Source("a trim router's nose", "Ø25 round its collet nut", "typical",
                      note="assumed: no maker gives it; measure yours, Spindle(..., nose_d=)")
ROUTER_POWER = Source("a 1.25hp trim router's power at the cutter", "about 450W", "typical",
                      url="https://shapeokoenthusiasts.gitbook.io/shapeoko-cnc-a-to-z/feeds-and-speeds-basics",
                      note="the Shapeoko handbook's; the makers give input power only")
BODY_ASSUMED = Source("a trim router's motor body above its clamp band", "its clamp's diameter, 150mm long",
                      "typical", note="assumed: the makers give the overall length with a base fitted")


# --- collets --------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class ColletSpec(_BoughtIn):
    """A collet and its nut: it holds shanks `range_min` to `range_max` (each collet of the set `collapse` down from
    its size), it is `length` long (how far a shank may go in: `None` when unpublished, then `insert_min` the least a
    maker allows), its nut `nut_d` x `nut_l`; its runout `runout` (a DIN 6499 form B collet's)."""

    kind: ClassVar[str] = "collet"
    aliases: ClassVar[tuple[str, ...]] = ("collet", "er collet", "er11", "er16", "er20")

    name: str
    range_min: Quantity
    range_max: Quantity
    nut_d: Quantity
    nut_l: Quantity
    length: Quantity | None = None
    insert_min: Quantity | None = None
    runout: Quantity | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'EndMill(..., collet="{self.name}")'


def _er(name, lo, hi, nut_d, nut_l, length, nut_src=REGO_FIX) -> ColletSpec:
    return ColletSpec(name, sourced(lo * mm, REGO_FIX), sourced(hi * mm, REGO_FIX), sourced(nut_d * mm, nut_src),
                      sourced(nut_l * mm, nut_src), sourced(length * mm, KENNAMETAL),
                      runout=sourced(0.015 * mm, REGO_FIX))


ER11 = _er("ER11", 0.5, 7.0, 19, 11.3, 18)
ERM11 = _er("ERM11", 0.5, 7.0, 16, 12.0, 18)  # the mini nut on a 52mm DC spindle
ER16 = _er("ER16", 0.5, 10, 28, 17.5, 27.5)
ER20 = _er("ER20", 0.5, 13, 34, 19.0, 31.5)
C3D_ER11_8 = ColletSpec("C3D_ER11_8", sourced(8 * mm, C3D_COLLET), sourced(8 * mm, C3D_COLLET), sourced(19 * mm, REGO_FIX),
                      sourced(11.3 * mm, REGO_FIX), sourced(18 * mm, KENNAMETAL))
ROUTER_1_4 = ColletSpec("ROUTER_1_4", sourced(0.25 * inch, MAKITA), sourced(0.25 * inch, MAKITA),
                        sourced(25 * mm, NOSE_ASSUMED), sourced(20 * mm, NOSE_ASSUMED),
                        insert_min=sourced(20 * mm, BOSCH_INSERT))
ROUTER_8MM = ColletSpec("ROUTER_8MM", sourced(8 * mm, KRESS), sourced(8 * mm, KRESS), sourced(20 * mm, NOSE_ASSUMED),
                        sourced(20 * mm, NOSE_ASSUMED), insert_min=sourced(20 * mm, BOSCH_INSERT))
COLLETS = {c.name: c for c in (ER11, ERM11, ER16, ER20, C3D_ER11_8, ROUTER_1_4, ROUTER_8MM)}


def collet(name: str = "ER11") -> ColletSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in COLLETS:
        _refuse("collet", name, ", ".join(COLLETS), "ColletSpec(...) from your collet's maker")
    return COLLETS[key]


# --- cutters --------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class EndMillSpec(_BoughtIn):
    """An end mill: `shank` x `oal` overall, cutting `d` over `flute_l`, `flutes`, `end` "flat" or "ball"."""

    kind: ClassVar[str] = "end_mill"
    aliases: ClassVar[tuple[str, ...]] = ("end mill", "endmill", "cutter", "router bit", "bit", "upcut", "downcut",
                                          "o-flute", "single flute")

    name: str
    shank: Quantity
    d: Quantity
    flute_l: Quantity
    oal: Quantity
    flutes: int = 2
    end: str = "flat"
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'EndMill("{self.name}", collet="ER11")'

    def extra(self) -> dict:
        return {"flutes": self.flutes, "end": self.end}


def _c3d(name, shank, d, flute, oal, flutes, end="flat") -> EndMillSpec:
    return EndMillSpec(name, sourced(shank * inch, C3D_CUTTERS), sourced(d * inch, C3D_CUTTERS),
                       sourced(flute * inch, C3D_CUTTERS), sourced(oal * inch, C3D_CUTTERS), flutes, end)


C3D_102 = _c3d("C3D_102", 0.125, 0.125, 0.5, 1.5, 2)
C3D_274Z = _c3d("C3D_274Z", 0.125, 0.125, 0.5, 1.5, 1)
C3D_201 = _c3d("C3D_201", 0.25, 0.25, 0.75, 2.5, 3)
C3D_205E = _c3d("C3D_205E", 0.25, 0.25, 1.0, 2.5, 2)
C3D_251 = _c3d("C3D_251", 0.25, 0.25, 0.75, 2.5, 2)
C3D_278Z = _c3d("C3D_278Z", 0.25, 0.25, 0.75, 2.5, 1)
C3D_211 = EndMillSpec("C3D_211", *(sourced(v * mm, C3D_CUTTERS) for v in (8, 8, 26, 75)), 2)
END_MILLS = {e.name: e for e in (C3D_102, C3D_274Z, C3D_201, C3D_205E, C3D_251, C3D_278Z, C3D_211)}


def end_mill(name: str = "C3D_201") -> EndMillSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in END_MILLS:
        _refuse("EndMill", name, ", ".join(END_MILLS) + " (Carbide 3D)", "EndMill(spec=EndMillSpec(...))")
    return END_MILLS[key]


def stickout(cutter: EndMillSpec, holder: ColletSpec, insert: Quantity | None = None) -> Quantity:
    """How far the cutter's tip stands out of the nut's face: its overall length less what the collet holds, the
    least of the collet's length and the shank's (no flutes inside the collet), or `insert` (R1 research: tip =
    nut face - (OAL - insertion))."""
    shank_l = cutter.oal.value - cutter.flute_l.value
    if insert is not None:
        held = insert.value
    elif holder.length is not None:
        held = min(holder.length.value, shank_l)
    else:
        held = min(holder.insert_min.value, shank_l)
    return Quantity(cutter.oal.value - held, "length")


# --- heads ----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class ToolSpec(_BoughtIn):
    """A spindle or trim router as a bought part: `family` "spindle" or "router"; its clamp band `clamp_d` (the body
    its mount grips; `band` long where the maker draws one), its body `body_l` above the band's lower edge, its nose
    from there to the collet nut's face (`nose`, None where unpublished: a parameter), the nose's `nose_d` (its nut's);
    `mass`; `power_in` (its rating) and `power_out` (at the cutter, estimated where only input is given); `rpm_min` to
    `rpm_max`; its `collet`; `runout`."""

    kind: ClassVar[str] = "spindle"
    aliases: ClassVar[tuple[str, ...]] = ("spindle", "router", "trim router", "dc spindle", "vfd spindle",
                                          "milling motor")

    name: str
    family: str
    clamp_d: Quantity
    body_l: Quantity
    nose_d: Quantity
    mass: Quantity
    power_in: Quantity
    power_out: Quantity
    rpm_min: Quantity
    rpm_max: Quantity
    collet: str = "ER11"
    nose: Quantity | None = None
    band: Quantity | None = None
    runout: Quantity | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Spindle("{self.name}", nose=...)' if self.nose is None else f'Spindle("{self.name}")'

    @property
    def material(self) -> str:
        """Its effective material: its mass over its modelled body (`aicad.process.MATERIALS`)."""
        return "spindle_" + self.name.lower()

    def extra(self) -> dict:
        return {"collet": self.collet, "nose": f"{self.nose}" if self.nose is not None else "a parameter: nose="}


def _head(name, family, clamp, body, nose_d, kg, p_in, p_out, lo, hi, collet_name, src, *, nose=None, band=None,
          runout=None, clamp_src=None, body_src=None, nose_d_src=None, mass_src=None, out_src=None):
    """A head's spec, each value on `src` unless its own source is given (a trim router's clamp, body, nose and
    power at the cutter are others': typical)."""
    def s(x, own=None):
        return sourced(x, own or src)

    return ToolSpec(name, family, s(clamp * mm, clamp_src), s(body * mm, body_src), s(nose_d * mm, nose_d_src),
                    s(kg * 1000 * g, mass_src), s(p_in * W), s(p_out * W, out_src), s(lo * rpm), s(hi * rpm),
                    collet_name, None if nose is None else s(nose * mm), None if band is None else s(band * mm),
                    None if runout is None else s(runout * mm))


DC52_500W = _head("DC52_500W", "spindle", 52, 155, 16, 1.4, 500, 190, 3000, 12000, "ERM11", DC52, runout=0.05)
VFD65_1500W = _head("VFD65_1500W", "spindle", 65, 195, 19, 3.0, 1500, 1500, 8000, 24000, "ER11", VFD65)
VFD80_2200W = _head("VFD80_2200W", "spindle", 80, 213, 35, 5.4, 2200, 2200, 7500, 24000, "ER20", VFD80, runout=0.01)
MAKITA_RT0701C = _head("MAKITA_RT0701C", "router", 65, 150, 25, 1.8, 710, 450, 10000, 30000, "ROUTER_1_4", MAKITA,
                       clamp_src=MAKITA_CLAMP, body_src=BODY_ASSUMED, nose_d_src=NOSE_ASSUMED, out_src=ROUTER_POWER)
DEWALT_DWP611 = _head("DEWALT_DWP611", "router", 69, 150, 25, 2.09, 840, 450, 16000, 27000, "ROUTER_1_4", DEWALT,
                      clamp_src=DEWALT_TYPICAL, body_src=BODY_ASSUMED, nose_d_src=NOSE_ASSUMED, mass_src=DEWALT_TYPICAL,
                      out_src=ROUTER_POWER)
KRESS_800 = _head("KRESS_800", "router", 43, 228.3 + 24, 20, 1.4, 800, 420, 10000, 29000, "ROUTER_8MM", KRESS,
                  nose=27.7, band=24, nose_d_src=NOSE_ASSUMED)
SPINDLES = {h.name: h for h in (DC52_500W, VFD65_1500W, VFD80_2200W, MAKITA_RT0701C, DEWALT_DWP611,
                                KRESS_800)}


def spindle(name: str = "DC52_500W") -> ToolSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in SPINDLES:
        _refuse("Spindle", name, ", ".join(SPINDLES), "Spindle(spec=ToolSpec(...)) from your spindle's drawing")
    return SPINDLES[key]


ITEMS = [*SPINDLES.values(), *COLLETS.values(), *END_MILLS.values()]

__all__ = ["COLLETS", "ColletSpec", "END_MILLS", "EndMillSpec", "SPINDLES", "ToolSpec", *COLLETS, *END_MILLS,
           *SPINDLES, "collet", "end_mill", "spindle", "stickout"]
__all__ = [n for n in dict.fromkeys(__all__) if n.isidentifier() and n in globals()]
```

- [ ] **Step 5: The parts.** `src/aicad/parts/tools.py`:

```python
"""A router's cutting head as parts (R1 spec §2): `Spindle` (a spindle or trim router: its clamp band, its body, its
nose to the collet nut's face) and `EndMill` (its shank and flutes, its tip where the collet's hold leaves it). The
cutting force acts at the cutter's `tip`: `Load(self.cutter.tip, ...)`. Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder
from aicad.core.part import Part
from aicad.core.units import Length, mm
from aicad.errors import caller_source
from aicad.parts.data import PartError, _plain
from aicad.parts.tool_data import (C3D_201, ER11, DC52_500W, ColletSpec, EndMillSpec, ToolSpec, collet,
                                   end_mill, spindle, stickout)


class Spindle(Part):
    """A spindle or trim router (`Spindle("DC52_500W", nose=45*mm)`): its tool axis along z, the clamp band's lower
    edge at z = 0, its body up to `body_l` (the band its mount grips: the body's diameter, `clamp_d`; a Kress its 24mm
    collar under a 67 x 71mm body), its nose down to the collet nut's face at z = -nose. `nose` (from the band's
    lower edge to the nut's face) is the maker's where one publishes it (the Kress's 27.7mm) and else a parameter:
    measure yours (no maker of a 52, 65 or 80mm spindle or a Makita or DeWalt publishes it; a wrong one moves the tip
    and every Z check). Ports `clamp` (the band's lower edge on the axis, n +z: the mount's bore seats it), `nut`
    (the nut's face on the axis, n -z: `joint(self.spindle.nut, self.cutter.nut)` puts a cutter in its collet),
    `top`. A cutter's shank sits inside its nose by design: no no_interference between them. Its material is an
    effective density, so it weighs its catalogue mass."""

    process = "none"
    spec: ToolSpec = DC52_500W
    nose: Length = 0 * mm  # 0: the spec's (a parameter where the spec has none)
    nose_d: Length = 0 * mm  # 0: the spec's

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = spindle(name)
        super().__init__(**params)

    @property
    def material(self) -> str:
        return self.spec.material

    def build(self):
        s = self.spec
        nose = self.nose if self.nose.value > 0 else (_plain(s.nose) if s.nose is not None else None)
        if nose is None:
            raise PartError(f"Spindle(\"{s.name}\") needs nose=, from its clamp band's lower edge to its collet nut's "
                            f"face: no maker publishes it (only the Kress 800's, 27.7mm); measure yours, "
                            f"Spindle(\"{s.name}\", nose=45*mm)", source=caller_source())
        r = _plain(s.clamp_d) / 2
        if s.band is not None:  # a router with a drawn collar: the band, a body above it
            band = _plain(s.band)
            self.band = Cylinder(r, band)
            self.body = Box(67.1 * mm, 71.4 * mm, _plain(s.body_l) - band).at(0 * mm, 0 * mm, band)
        else:
            self.body = Cylinder(r, _plain(s.body_l))
        d = self.nose_d if self.nose_d.value > 0 else _plain(s.nose_d)
        self.nose_body = Cylinder(d / 2, nose).at(0 * mm, 0 * mm, -nose)
        self.clamp_frame = Datum.frame(normal="+z")
        self.nut_frame = Datum.frame(at=(0 * mm, 0 * mm, -nose), normal="-z")
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.body_l)), normal="+z")
        self.port("clamp", self.clamp_frame, hardware=s)
        self.port("nut", self.nut_frame)
        self.port("top", self.top_frame)


class EndMill(Part):
    """An end mill (`EndMill("C3D_201", collet=collet("ER11"))`): its tip at z = 0, its flutes up to `flute_l`, its
    shank up to `oal`; held in `collet` to the least of the collet's length and its shank's (no flutes inside), or
    `insert` (a trim router's collet depth is unpublished: Bosch's 20mm least), so its tip stands `stickout` out of the
    nut's face. A shank outside the collet's range is refused (an 8mm shank in a DIN ER11: an ER16, ER20 or a named
    vendor collet). Ports `tip` (z = 0, n -z: where the cutting force acts, `Load(self.cutter.tip, ...)`), `nut` (the
    plane that meets the nut's face, n +z: `joint(self.spindle.nut, self.cutter.nut)`), `top`."""

    process = "none"
    material = "steel"
    spec: EndMillSpec = C3D_201
    collet: ColletSpec = ER11
    insert: Length = 0 * mm  # 0: as deep as the collet holds it

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = end_mill(name)
        if isinstance(params.get("collet"), str):
            params["collet"] = collet(params["collet"])
        super().__init__(**params)

    @property
    def stickout(self):
        return stickout(self.spec, self.collet, self.insert if self.insert.value > 0 else None)

    def build(self):
        s, c = self.spec, self.collet
        shank = s.shank.value
        if not c.range_min.value - 1e-9 <= shank <= c.range_max.value + 1e-9:
            raise PartError(f"EndMill(\"{s.name}\"): its {s.shank} shank is outside the {c.name}'s "
                            f"{c.range_min} to {c.range_max} ({c.range_max.source.title}): a collet that holds it "
                            f"(an ER16 or ER20; a named vendor collet, collet=\"C3D_ER11_8\")",
                            source=caller_source())
        flute, oal = _plain(s.flute_l), _plain(s.oal)
        self.flutes = Cylinder(_plain(s.d) / 2, flute)
        self.shank = Cylinder(_plain(s.shank) / 2, oal - flute).at(0 * mm, 0 * mm, flute)
        self.tip_frame = Datum.frame(normal="-z")
        self.nut_frame = Datum.frame(at=(0 * mm, 0 * mm, self.stickout), normal="+z")
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, oal), normal="+z")
        self.port("tip", self.tip_frame, hardware=s)
        self.port("nut", self.nut_frame)
        self.port("top", self.top_frame)
```

- [ ] **Step 6: The densities, the package, the catalog.** `src/aicad/process.py`, at the end of `MATERIALS`:

```python
    # R1: effective densities of aicad.parts.Spindle's bodies (its clamp band's cylinder, body_l long; a Kress its
    # collar and a 67.1 x 71.4mm body), so each weighs its catalogue mass (the nose, a parameter, left out)
    "spindle_dc52_500w": 4.253, "spindle_vfd65_1500w": 4.636, "spindle_vfd80_2200w": 5.044,
    "spindle_makita_rt0701c": 3.616, "spindle_dewalt_dwp611": 3.726, "spindle_kress_800": 1.240,
```

  `src/aicad/parts/__init__.py`: after the `screw_data` imports add `from aicad.parts import tool_data  # R1: spindles, collets and cutters` and `from aicad.parts.tool_data import *  # noqa: F403`; after `from aicad.parts.servos import Servo, ServoHorn` add `from aicad.parts.tools import EndMill, Spindle`; `__all__` gains `"EndMill", "Spindle", "tool_data", *tool_data.__all__,`. `src/aicad/catalog/__init__.py`, `all_items()`: `from aicad.parts.tool_data import ITEMS as TOOLS` and return `[*ITEMS, *BOUGHT_IN, *DRIVES, *SCREWS, *TOOLS]`.

- [ ] **Step 7: The pin.** `tests/test_process.py:151`: the set of `MATERIALS` gains, after `"hardboard"`,

```python
                              # R1 Task 4: the spindles' effective densities
                              "spindle_dc52_500w", "spindle_vfd65_1500w", "spindle_vfd80_2200w",
                              "spindle_makita_rt0701c", "spindle_dewalt_dwp611", "spindle_kress_800"}
```

- [ ] **Step 8: Run the tests.**

Run: `uv run pytest tests/parts/test_r1_tools.py tests/test_process.py tests/test_catalog.py tests/parts/test_catalog.py tests/test_message_values.py tests/test_meta.py tests/core/test_g2b_units.py -q`
Expected: PASS.

- [ ] **Step 9: Commit.**

```bash
git add src/aicad/parts/tool_data.py src/aicad/parts/tools.py src/aicad/core/units.py src/aicad/__init__.py \
  src/aicad/process.py src/aicad/parts/__init__.py src/aicad/catalog/__init__.py tests/parts/test_r1_tools.py \
  tests/test_process.py
git commit -m "R1 Task 4: spindles and trim routers, ER collets and cutters, the tool tip from the stickout; the watt

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 5: T-slot extrusions, T-nuts, brackets, M8 and the catalog section in holds (model: opus)

**Files:**
- Create: `src/aicad/parts/frame_data.py` (extrusions, T-nuts, brackets; Task 10 adds the drag chains), `src/aicad/parts/frame.py` (`Extrusion`, `TNut`, `Bracket`; Task 10 adds `DragChain`).
- Modify: `src/aicad/catalog/data.py` (M8, its counterbore and clearances), `src/aicad/catalog/__init__.py` (M8; `all_items`), `src/aicad/__init__.py` (M8), `src/aicad/process.py` (the extrusions' densities, EN AW-6063), `src/aicad/parts/__init__.py`.
- Modify: `src/aicad/structure/data.py` (`Metal.g`; EN AW-6063 under its own name and each extrusion's material), `src/aicad/kernel/members.py` (`catalog_region`; `build_member(..., g=)` reads a part's `catalog_section()`), `src/aicad/kernel/frame_model.py` (passes a maker's G), `src/aicad/kernel/structure.py` (`_section_text` names a catalog section).
- Create: `tests/parts/test_r1_frame.py`, `tests/structure/test_r1_extrusion.py`.
- Edit (pins, R1: M8, the T-nuts, the extrusions' materials join their registries, pre-ratified): `tests/test_catalog.py` (its imports and the `"nut"`, `"screw"`, `"bolt"` rows), `tests/test_project.py:373`, `tests/test_process.py:151` and `:215`, `tests/cards/test_wood_screws.py:547`.
- Run also: `tests/test_catalog.py`, `tests/test_project.py`, `tests/test_process.py`, `tests/cards/test_wood_screws.py`, `tests/holes/test_catalog.py`, `tests/layout/test_catalog_allow.py`, `tests/structure/test_holds.py`, `tests/structure/test_members.py`, `tests/structure/test_materials.py`, `tests/structure/test_frame.py`, `tests/structure/test_a1_holds.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* Task 1's stated holes; the E1 frame model (`kernel.members`: `own_axes`, `stations`, `slice_regions`, `Member`, `_group`; `structure.sections.make`).
- *Produces:* the Names table's frame names; a part with a `catalog_section()` method (returning `area`, `ix`, `iy`, `j`, `w`, `h`, `j_source`) is a catalog section in `holds`, along its own z; `Metal.g`. Task 10 extends `frame_data.py` and `frame.py`.

Decisions 15 to 17 hold the why; Measured 3 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_r1_frame.py`:

```python
"""T-slot extrusions, their T-nuts and corner brackets (R1 spec §2): Misumi's sections and masses, the slots a T-nut
sits in, the tapped ends, a bracketed corner whose screws fit and are reached, M8 in the catalog."""
import pytest

from aicad import M5, M8, Assembly, build, deg, evaluate, joint, mm, no_interference, reach, screw_fits
from aicad.catalog import clearance_table
from aicad.kernel.faces import bounds, volume_props
from aicad.parts import Bracket, Extrusion, PartError, TNut, frame_data as fd
from aicad.process import MATERIALS


@pytest.mark.parametrize("name, area, ix, iy, kg_m, tap", [
    ("HFS5-2020", 183, 7420, 7420, 0.50, "M5"),
    ("HFS5-2040", 324, 51300, 13580, 0.88, "M5"),
    ("HFS6-3030", 333, 28300, 28300, 0.90, "M8"),
])
def test_the_profiles_are_misumis(name, area, ix, iy, kg_m, tap):
    s = fd.extrusion(name)
    assert s.area.value == pytest.approx(area) and s.ix.value == pytest.approx(ix) and s.iy.value == pytest.approx(iy)
    assert s.mass_per_m.value == pytest.approx(kg_m * 1000) and s.tap.name == tap
    assert s.j.value == pytest.approx(0.1 * iy) and s.j.source is fd.TORSION_TYPICAL  # labelled: none published
    assert s.ix.source.kind == "maker"


def test_a_profile_by_its_size_alone():
    assert fd.extrusion("2040") is fd.HFS5_2040 and fd.extrusion("3060") is fd.HFS6_3060
    with pytest.raises(PartError) as exc:
        fd.extrusion("4080")
    assert "HFS5-2020, HFS5-2040" in exc.value.message


@pytest.mark.parametrize("name", list(fd.EXTRUSIONS))
def test_each_profile_weighs_misumis_mass_per_metre(name):
    part = Extrusion(name, length=1000 * mm)
    grams = volume_props(evaluate(part).body.shape).Mass() / 1000 * MATERIALS[part.material]
    assert grams == pytest.approx(fd.EXTRUSIONS[name].mass_per_m.value, rel=0.005)


def test_a_2040_has_six_slots_and_tapped_ends():
    beam = Extrusion("HFS5-2040", length=200 * mm).record()
    slots = sorted(n for n in beam.ports if n.startswith("slot_"))
    assert slots == ["slot_-x0", "slot_-x1", "slot_-y0", "slot_x0", "slot_x1", "slot_y0"]
    assert str(beam.end_a.spec) == "hole.tapped(M5)" and beam.ports["bottom"].hardware is fd.HFS5_2040


class Corner(Assembly):
    """A 2020 post, a 2020 beam butting its +x face, an HBLFSN5 in the corner above the beam, a T-nut under each
    hole: the beam's top slot under leg a, the post's +x slot behind leg b."""

    def build(self):
        self.post = Extrusion("HFS5-2020", length=200 * mm)
        self.beam = Extrusion("HFS5-2020", length=200 * mm).at(10 * mm, 0 * mm, 78 * mm, axis="+x")  # top at z 88
        self.bracket = Bracket("HBLFSN5")
        joint(self.post.slot_x0, self.bracket.face_b)  # its back on the post's +x slot, at z = 100
        self.nut_a = TNut("HNTT5-5").at(22 * mm, 0 * mm, 88 * mm, turn=90 * deg)
        self.nut_b = TNut("HNTT5-5").at(10 * mm, 0 * mm, 100 * mm, axis="+x")

    def checks(self):
        for a, b in ((self.post, self.beam), (self.bracket, self.post), (self.bracket, self.beam),
                     (self.nut_a, self.beam), (self.nut_b, self.post)):
            yield no_interference(a, b)
        yield screw_fits(M5, 10 * mm, through=self.bracket.holes_a, into=self.nut_a.thread)
        yield screw_fits(M5, 10 * mm, through=self.bracket.holes_b, into=self.nut_b.thread)
        yield reach(self.bracket.holes_a)
        yield reach(self.bracket.holes_b)


def test_a_bracketed_corner_fits_and_its_screws_are_reached():
    result = build(Corner())
    assert result.ok and all(c.passed for c in result.checks), [c.message for c in result.checks]
    nut = bounds(result.built.children["nut_a"].shape)
    assert nut[2] == pytest.approx(82.2) and nut[5] == pytest.approx(88.0)  # 5.8 deep in the 6mm slot, flush


def test_the_brackets_rating_is_misumis():
    b = fd.bracket("HBLFSN5")
    assert b.allowable.value == pytest.approx(1176) and b.allowable.source is fd.MISUMI_BRACKETS
    assert b.leg.source is fd.BRACKET_TYPICAL and b.screw is M5 and fd.HBLFSSW5.holes == 2
    assert fd.t_nut("hntt6-6").screw.name == "M6" and fd.t_nut("HNTT6-6").slot.value == 8


def test_m8_is_in_the_catalog():
    assert (M8.d, M8.head_d, M8.head_h, M8.pitch) == (8 * mm, 13 * mm, 8 * mm, 1.25 * mm)
    assert clearance_table(M8) == {"close": 8.4 * mm, "normal": 9 * mm, "loose": 10 * mm}
```

  `tests/structure/test_r1_extrusion.py`:

```python
"""An extrusion in `holds` (R1 spec §2, §7): its catalog section, never a slice (a slice reads the centre bore as a
closed cell and its torsion stiffness orders of magnitude high), with EN AW-6063's E, G and yield (Hydro)."""
import pytest

from aicad import Assembly, Load, N, Support, build, holds, mm
from aicad.parts import Extrusion, frame_data as fd
from aicad.structure import data as sdata


class Post(Assembly):
    profile = "HFS5-2020"

    def build(self):
        self.beam = Extrusion(self.profile, length=300 * mm)

    def checks(self):
        yield holds(self.beam, loads=Load(self.beam.top, (10 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.beam.bottom, "fixed"))


@pytest.fixture(scope="module")
def post():
    return build(Post())


def test_holds_reads_the_catalog_section(post):
    [c] = post.checks
    assert c.passed, c.message
    record = " ".join(str(i.value) + " " + (i.source or "") for i in c.inputs)
    assert "J 742mm⁴ (catalog)" in record and "the maker's catalogue section" in record, record
    assert "A 183mm²" in record and "I1 7.42e+03mm⁴" in record
    assert "yield 130MPa (Hydro EN AW-6063 data sheet, maker)" in record


def test_the_cantilever_bends_as_its_catalog_section_says(post):
    """10N at the top of a 300mm 2020 post: F·L³/(3·E·I) with Hydro's E 69GPa and Misumi's 7,420mm⁴, 0.176mm (shear
    adds under 1%)."""
    [c] = post.checks
    expected = 10 * 300 ** 3 / (3 * 69000 * 7420)
    moved = float(c.message.split("moves its loads ")[1].split("mm")[0])
    assert moved == pytest.approx(expected, rel=0.01), c.message


def test_6063_is_a_metal_of_its_own_with_its_shear_modulus():
    m = sdata.material("aluminium_6063")
    assert (m.e.value, m.yield_.value, m.g.value) == (69000, 130, 26000) and m.g.source is fd.HYDRO
    assert sdata.material(fd.HFS5_2020.material).e is m.e  # each extrusion's effective material reads it
```

- [ ] **Step 2: Run them, see them fail.**

Run: `uv run pytest tests/parts/test_r1_frame.py tests/structure/test_r1_extrusion.py -q`
Expected: FAIL (`cannot import name 'M8' from 'aicad'`).

- [ ] **Step 3: The data.** `src/aicad/parts/frame_data.py` (Misumi's tables, Hydro's 6063, the typical slot, nut and bracket envelopes; `frame_motors_chains.md` §1 and §2):

```python
"""A router's frame, bought in (R1 spec §2): aluminium T-slot extrusions (Misumi HFS5 and HFS6: their slot, section
properties and mass; the torsion constant item and Bosch publish for their own 40x40s, and a labelled 0.1·I where
Misumi publishes none), the T-nuts that sit in their slots and the corner brackets with Misumi's allowable loads.
Every value is a `Sourced` value or a `Factor` on its `Source`.

The numbers come from docs/superpowers/research/research_notes/Router drive parts and tool tip/
frame_motors_chains.md (retrieved 2026-10-12).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.catalog import M3, M4, M5, M6, M8, Bolt
from aicad.core.units import Quantity, g, m, mm, require
from aicad.errors import caller_source
from aicad.parts.data import _BoughtIn, _refuse

# --- sources --------------------------------------------------------------------------------------------------------

MISUMI_5 = Source("Misumi aluminium extrusions, 5 series (slot 6)", "p. 2-529 and 2-531/532: mass, A, Ix, Iy; the "
                  "drawing's Ø4.2 bore (M5) and slot callout", "maker",
                  url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_529.pdf",
                  note="HFS5 is A6N01SS-T5 or 6005A-T5 (US page), EN AC-51400-T5 (German page): both T5")
MISUMI_6 = Source("Misumi aluminium extrusions, 6 series (slot 8)", "p. 2-571 (3030), 2-573 (3060): mass, A, Ix, Iy; "
                  "the drawing's Ø6.8 bore (M8)", "maker", url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_571.pdf")
TORSION_TYPICAL = Source("an open T-slot profile's torsion constant", "It about 0.1 of its smaller I", "typical",
                         url="https://www.item24.com/en-gb/directlink/pro/2603",
                         note="assumed (R1 research): Misumi publishes no It; item's 20x20 has It/I 0.097, item's "
                              "and Bosch's 40x40s 0.13 to 0.15 (item Profile 8 40x40: It 1.88cm⁴ of Ix 13.96; Bosch "
                              "40x40L: 1.3 of 9.1). Never slice the profile: its centre bore reads as a closed cell")
SLOT_TYPICAL = Source("a T-slot's depth", "HFS5 6mm (the 2mm lip and the 4mm cavity of Misumi's slot callout), HFS6 "
                      "7mm (its callout)", "typical",
                      note="assumed: the slot is modelled as a straight channel its opening wide, so a T-nut's core "
                           "sits in it; the real cavity is wider under the lip")
HYDRO = Source("Hydro EN AW-6063 data sheet", "E 69GPa, G 26GPa; EN 755-2 T5 (t ≤ 10mm) Rp0.2 130MPa", "maker",
               url="https://hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/"
                   "hydro-en-aw-6063.pdf",
               note="the conservative T5 alloy of the T-slot families; Misumi's HFS alloys are stronger")


@dataclass(frozen=True, repr=False)
class ExtrusionSpec(_BoughtIn):
    """An aluminium T-slot extrusion: `w` (along its own x) x `h` (along y) on a `module` grid, a slot `slot` wide
    centred on each module of each side, `slot_depth` deep (modelled a straight channel); its section's `area`, `ix`
    (about its own x: its height bends about it, a 2040's strong axis) and `iy`, its torsion constant `j` (labelled:
    no maker publishes Misumi's), `mass_per_m`; each end tapped `tap` (the centre bore its drill)."""

    kind: ClassVar[str] = "extrusion"
    aliases: ClassVar[tuple[str, ...]] = ("extrusion", "t-slot", "tslot", "aluminium extrusion", "aluminum extrusion",
                                          "profile", "2020", "2040", "2080", "4040", "3030", "3060", "hfs5", "hfs6")

    name: str
    w: Quantity
    h: Quantity
    module: Quantity
    slot: Quantity
    slot_depth: Quantity
    area: Quantity
    ix: Quantity
    iy: Quantity
    j: Quantity
    mass_per_m: Quantity
    tap: Bolt = M5
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Extrusion("{self.name}", length=...)'

    @property
    def material(self) -> str:
        """Its effective material (`aicad.process.MATERIALS`): its mass per metre over its modelled section."""
        return "extrusion_" + self.name.lower().replace("-", "_")

    def slots(self) -> tuple:
        """Each slot's centre on its side, `((side, offset), ...)`: side "+x", "-x", "+y", "-y", offset along it."""
        out = []
        for side, length in (("+y", self.w.value), ("-y", self.w.value), ("+x", self.h.value), ("-x", self.h.value)):
            k = round(length / self.module.value)
            out += [(side, (i - (k - 1) / 2) * self.module.value) for i in range(k)]
        return tuple(out)

    def body_area(self) -> float:
        """The modelled section's area (mm²): its outline less its slots' channels."""
        return self.w.value * self.h.value - len(self.slots()) * self.slot.value * self.slot_depth.value

    def extra(self) -> dict:
        return {"slot": f"{self.slot}", "tap": self.tap.name, "J": f"{self.j} ({self.j.source.kind})"}


def _profile(name, w, h, module, slot, depth, kg, area, i_a, i_b, tap, source) -> ExtrusionSpec:
    """Misumi's (Ix, Iy) as `i_a`, `i_b` (cm⁴): the larger about the part's own x (its height h, the longer side,
    along y)."""
    ix, iy = max(i_a, i_b), min(i_a, i_b)
    v = lambda x: sourced(x * mm, source)  # noqa: E731
    return ExtrusionSpec(name, v(w), v(h), v(module), v(slot), sourced(depth * mm, SLOT_TYPICAL),
                         sourced(Quantity(area, "area"), source), sourced(Quantity(ix * 1e4, "L4 M0 T0 A0"), source),
                         sourced(Quantity(iy * 1e4, "L4 M0 T0 A0"), source),
                         sourced(Quantity(0.1 * iy * 1e4, "L4 M0 T0 A0"), TORSION_TYPICAL),
                         sourced(kg * 1000 * g / m, source), tap)


#                           name         w   h   mod slot depth kg/m  A    Ix     Iy    tap
HFS5_2020 = _profile("HFS5-2020", 20, 20, 20, 6, 6.0, 0.50, 183, 0.742, 0.742, M5, MISUMI_5)
HFS5_2040 = _profile("HFS5-2040", 20, 40, 20, 6, 6.0, 0.88, 324, 1.358, 5.13, M5, MISUMI_5)
HFS5_2080 = _profile("HFS5-2080", 20, 80, 20, 6, 6.0, 1.64, 605, 2.56, 36.0, M5, MISUMI_5)
HFS5_4040 = _profile("HFS5-4040", 40, 40, 20, 6, 6.0, 1.28, 472, 8.89, 8.89, M5, MISUMI_5)
HFS6_3030 = _profile("HFS6-3030", 30, 30, 30, 8, 7.0, 0.9, 333, 2.83, 2.83, M8, MISUMI_6)
HFS6_3060 = _profile("HFS6-3060", 30, 60, 30, 8, 7.0, 1.6, 592, 5.33, 20.56, M8, MISUMI_6)
EXTRUSIONS = {e.name: e for e in (HFS5_2020, HFS5_2040, HFS5_2080, HFS5_4040, HFS6_3030, HFS6_3060)}
ALUMINIUM_6063 = (sourced(Quantity(69000, "stress"), HYDRO), sourced(Quantity(130, "stress"), HYDRO),
                  sourced(Quantity(26000, "stress"), HYDRO))  # E, yield (T5), G


def extrusion(name: str = "HFS5-2020") -> ExtrusionSpec:
    """A Misumi T-slot extrusion by name: "HFS5-2020" (or "2020"), 2040, 2080, 4040 (slot 6), "HFS6-3030", 3060 (slot
    8)."""
    key = name.strip().upper() if isinstance(name, str) else None
    if key is not None and key.isdigit():
        key = next((k for k in EXTRUSIONS if k.endswith(key)), key)
    if key not in EXTRUSIONS:
        _refuse("Extrusion", name, ", ".join(EXTRUSIONS) + " (Misumi; 40-series slot-8 and slot-10 profiles are other "
                "makers')", "Extrusion(spec=ExtrusionSpec(...)) from your profile's drawing")
    return EXTRUSIONS[key]


# --- T-nuts and corner brackets ---------------------------------------------------------------------------------------

MISUMI_NUTS = Source("Misumi nuts for aluminium extrusions", "p. 2-557: pre-assembly HNTT5 (M3, M4, M5), its body "
                     "about 10 x 10 with a 5.8mm callout; the 6 series' brackets use HNTT6-6 (M6)", "maker",
                     url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_557.pdf")
NUT_TYPICAL = Source("a T-nut's core in its slot", "its slot's width less 0.4, 10mm long (12 on slot 8), its slot's "
                     "depth less 0.2 tall", "typical",
                     note="assumed: the nut drawn as the core that sits in the modelled channel; its wings under the "
                          "lip are not modelled (nor is the cavity they sit in)")
MISUMI_BRACKETS = Source("Misumi brackets for aluminium extrusions, allowable load per bracket", "p. 2-537 to 2-549 "
                         "(5 series: die-cast 2 x CBM5 1176N, double-width 4 screws 1470N, extruded 2 x M5 833N); "
                         "p. 2-585 on (6 series: die-cast 2 x CBM6 1176N, light HBLSP6 980N); 'the load applied when "
                         "all mounting holes of the brackets are fixed with screws and the brackets can hold the "
                         "position without break or sliding' (p. 2-535)", "maker",
                         url="https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_537.pdf",
                         note="a strength and slip rating: no maker publishes a bracket's rotational stiffness, so a "
                              "bracketed corner is near-pinned for racking (brace it)")
BRACKET_TYPICAL = Source("a die-cast corner bracket's envelope", "an L of two legs the profile's width wide, as long, "
                         "4mm thick (5 on slot 8); one hole per leg each screw pair side by side on a double-width "
                         "bracket; Ø5.3 for M5, Ø6.4 for M6", "typical",
                         note="assumed: Misumi's drawings were not tabulated (R1 research); the 5-series L bracket is "
                              "20 x 20 with Ø5.2 to 5.3 holes")


@dataclass(frozen=True, repr=False)
class TNutSpec(_BoughtIn):
    """A T-nut for a T-slot: its `slot` (the opening it fits), its `screw` (the thread it is tapped for), its core
    `width` (across the slot), `length` (along it) and `height` (into it, under the mouth)."""

    kind: ClassVar[str] = "t-nut"
    aliases: ClassVar[tuple[str, ...]] = ("t-nut", "tnut", "t nut", "tee nut", "slot nut", "hntt")

    name: str
    slot: Quantity
    screw: Bolt
    width: Quantity
    length: Quantity
    height: Quantity
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'TNut("{self.name}")'


def _tnut(name, slot, screw, length, depth) -> TNutSpec:
    return TNutSpec(name, sourced(slot * mm, MISUMI_NUTS), screw, sourced((slot - 0.4) * mm, NUT_TYPICAL),
                    sourced(length * mm, NUT_TYPICAL), sourced((depth - 0.2) * mm, NUT_TYPICAL))


HNTT5_3, HNTT5_4, HNTT5_5 = (_tnut(f"HNTT5-{s.name[1:]}", 6, s, 10, 6.0) for s in (M3, M4, M5))
HNTT6_5, HNTT6_6 = (_tnut(f"HNTT6-{s.name[1:]}", 8, s, 12, 7.0) for s in (M5, M6))
TNUTS = {t.name: t for t in (HNTT5_3, HNTT5_4, HNTT5_5, HNTT6_5, HNTT6_6)}


def t_nut(name: str = "HNTT5-5") -> TNutSpec:
    key = name.strip().upper().replace("_", "-") if isinstance(name, str) else None
    if key not in TNUTS:
        _refuse("TNut", name, ", ".join(TNUTS) + " (Misumi pre-assembly nuts: HNTT5 for slot 6, HNTT6 for slot 8)",
                "TNut(spec=TNutSpec(...))")
    return TNUTS[key]


@dataclass(frozen=True, repr=False)
class BracketSpec(_BoughtIn):
    """A corner bracket for T-slot profiles: an L of two legs `leg` long and `width` wide, `thickness` thick, for
    `slot`; `holes` per leg for its `screw` (`hole_d`, side by side across the width), and Misumi's `allowable`
    load per bracket (holding its place without breaking or sliding, every hole screwed)."""

    kind: ClassVar[str] = "bracket"
    aliases: ClassVar[tuple[str, ...]] = ("bracket", "corner bracket", "angle bracket", "l bracket", "hblfs")

    name: str
    slot: Quantity
    screw: Bolt
    leg: Quantity
    width: Quantity
    thickness: Quantity
    hole_d: Quantity
    holes: int
    allowable: Quantity
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Bracket("{self.name}")'

    def extra(self) -> dict:
        return {"allowable": f"{self.allowable} per bracket ({MISUMI_BRACKETS.where.split(';')[0]})",
                "screw": self.screw.name}


def _bracket(name, slot, screw, leg, width, t, hole_d, holes, allowable) -> BracketSpec:
    v = lambda x: sourced(x * mm, BRACKET_TYPICAL)  # noqa: E731
    return BracketSpec(name, sourced(slot * mm, MISUMI_BRACKETS), screw, v(leg), v(width), v(t), v(hole_d), holes,
                       sourced(Quantity(allowable, "force"), MISUMI_BRACKETS))


HBLFSN5 = _bracket("HBLFSN5", 6, M5, 20, 20, 4, 5.3, 1, 1176)
HBLFSSW5 = _bracket("HBLFSSW5", 6, M5, 20, 40, 4, 5.3, 2, 1470)
HBLTH5 = _bracket("HBLTH5", 6, M5, 20, 20, 4, 5.3, 1, 833)
HBLFSN6 = _bracket("HBLFSN6", 8, M6, 30, 30, 5, 6.4, 1, 1176)
HBLSP6 = _bracket("HBLSP6", 8, M6, 30, 30, 5, 6.4, 1, 980)
BRACKETS = {b.name: b for b in (HBLFSN5, HBLFSSW5, HBLTH5, HBLFSN6, HBLSP6)}


def bracket(name: str = "HBLFSN5") -> BracketSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in BRACKETS:
        _refuse("Bracket", name, ", ".join(BRACKETS) + " (Misumi: 5 series for slot 6, 6 series for slot 8)",
                "Bracket(spec=BracketSpec(...))")
    return BRACKETS[key]


ITEMS = [*EXTRUSIONS.values(), *TNUTS.values(), *BRACKETS.values()]
__all__ = ["ALUMINIUM_6063", "BRACKETS", "BracketSpec", "EXTRUSIONS", "ExtrusionSpec", "TNUTS", "TNutSpec", "HFS5_2020",
           "HFS5_2040", "HFS5_2080", "HFS5_4040", "HFS6_3030", "HFS6_3060", "HNTT5_3", "HNTT5_4", "HNTT5_5", "HNTT6_5",
           "HNTT6_6", *BRACKETS, "bracket", "extrusion", "t_nut"]
```

- [ ] **Step 4: The parts.** `src/aicad/parts/frame.py`:

```python
"""A router's frame parts (R1 spec §2): `Extrusion` (a Misumi T-slot profile: its outline, its slots as channels a
T-nut's core sits in, its tapped ends; in `holds` its catalog section, never a slice), `TNut` and `Bracket`. Pure
Python."""
from aicad.core.datums import Datum
from aicad.core.features import Box, Extrude, Holes
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, mm
from aicad.core.xyz import xyz
from aicad.hole import clearance, tapped
from aicad.parts.data import _plain
from aicad.parts.frame_data import (HBLFSN5, HFS5_2020, HNTT5_5, BracketSpec, ExtrusionSpec, TNutSpec, bracket,
                                    extrusion, t_nut)

TAP_DEPTH = 15 * mm  # an end tap's thread depth (typical, assumed: Misumi names the tap, not its depth)


class Extrusion(Part):
    """A T-slot extrusion (`Extrusion("HFS5-2040", length=400*mm)`, Misumi): its section in the part's xy plane
    (`w` along x, `h` along y, centred on the z axis), along +z from z = 0 to `length`; each slot a channel `slot`
    wide and `slot_depth` deep (a `TNut`'s core sits in it), each end tapped for its `tap` (`end_a` at z = 0,
    `end_b` at `length`: `screw_fits(M5, 20*mm, through=self.bracket.holes, into=self.beam.end_a)`). Ports
    `end_a`, `end_b` (the tapped holes), `bottom` (z = 0, n −z), `top` (z = length, n +z), and a frame on each slot's
    mouth at the middle of its length, n out of it: `slot_x0` (+x side), `slot_y0` (+y side), `slot_-x0`, `slot_-y0`,
    numbered along the side (a T-nut's place: `joint(self.beam.slot_y0, self.nut.slot)`). In `holds` it is its
    catalog section (A, Ix, Iy and J, the J labelled), never a slice of this body. Its material is an effective
    density, so it weighs Misumi's kg/m."""

    process = "none"
    spec: ExtrusionSpec = HFS5_2020
    length: Length = 300 * mm

    def __init__(self, name=None, length=None, **params):
        if name is not None:
            params["spec"] = extrusion(name)
        if length is not None:
            params["length"] = length
        super().__init__(**params)

    @property
    def material(self) -> str:
        return self.spec.material

    def catalog_section(self) -> dict:
        """Its section as `holds` reads it (R1 spec §2): the catalog's area, second moments about its own x and y (mm⁴)
        and torsion constant, and its outline (`w`, `h`), in its own axes."""
        s = self.spec
        return {"area": s.area.value, "ix": s.ix.value, "iy": s.iy.value, "j": s.j.value, "w": s.w.value,
                "h": s.h.value, "j_source": s.j.source}

    def build(self):
        s = self.spec
        w, h, L = _plain(s.w), _plain(s.h), self.length
        self.body = Box(w, h, L)
        slot, depth = _plain(s.slot), _plain(s.slot_depth)
        names = {"+x": "x", "-x": "-x", "+y": "y", "-y": "-y"}
        counts: dict = {}
        for side, offset in s.slots():
            k = counts.get(side, 0)
            counts[side] = k + 1
            normal = side
            u = offset * mm
            half = (w if side in ("+x", "-x") else h) / 2
            sign = 1 if side.startswith("+") else -1
            if side.endswith("x"):
                centre = (sign * (w / 2 - depth / 2), u, L / 2)
                mouth = (sign * w / 2, u, L / 2)
                size = (depth, slot, L)
            else:
                centre = (u, sign * (h / 2 - depth / 2), L / 2)
                mouth = (u, sign * h / 2, L / 2)
                size = (slot, depth, L)
            name = f"slot_{names[side]}{k}"
            setattr(self, f"{name}_cut_frame", Datum.frame(at=(centre[0], centre[1], L), normal="+z"))
            setattr(self, f"{name}_cut", Extrude(Sketch.rect(size[0], size[1]).on(getattr(self, f"{name}_cut_frame")),
                                                 L, cut=True))
            setattr(self, f"{name}_frame", Datum.frame(at=mouth, normal=normal))
            self.port(name, getattr(self, f"{name}_frame"))
        self.end_a = Holes(tapped(s.tap), TAP_DEPTH).through(self.body.bottom)
        self.end_b = Holes(tapped(s.tap), TAP_DEPTH).through(self.body.top)
        self.port("bottom", self.body.bottom, hardware=s)
        self.port("top", self.body.top)


class TNut(Part):
    """A T-nut in a T-slot (`TNut("HNTT5-5")`, Misumi): its core, top at z = 0 (the slot's mouth, flush), the rest
    below it in the slot, `length` along y; tapped through for its `screw` from the top. Ports `slot` (the top, n −z:
    `joint(self.beam.slot_y0, self.nut.slot)` sets it in that slot, along the profile with `turn=`), `thread` (the
    tapped hole, `screw_fits(M5, 10*mm, through=self.bracket.holes_a, into=self.nut.thread)`)."""

    process = "none"
    material = "steel"
    spec: TNutSpec = HNTT5_5

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = t_nut(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        h = _plain(s.height)
        self.body = Box(_plain(s.width), _plain(s.length), h).at(0 * mm, 0 * mm, -h)
        self.thread = Holes(tapped(s.screw)).through(self.body.top)  # through: the screw may pass into the slot
        self.mouth = Datum.frame(normal="-z")
        self.port("slot", self.mouth, hardware=s)
        self.port("screws", self.thread, hardware=s.screw)


class Bracket(Part):
    """A corner bracket (`Bracket("HBLFSN5")`, Misumi's allowable load, a typical envelope): an L, leg `a` along +x on
    z = 0 (its underside on one profile), leg `b` up +z at x = 0 (its back on the other), `width` along y, each
    `thickness` thick; each leg's holes for its `screw` drilled from inside the L, so the heads bear on it. Ports
    `face_a` (leg a's underside, n −z), `face_b` (leg b's back, n −x), `holes_a`, `holes_b` (the Holes:
    `screw_fits(M5, 10*mm, through=self.bracket.holes_a, into=self.nut_a.thread)`). Misumi rates it, every hole
    screwed, at `spec.allowable` (1176N for an HBLFSN5); no maker gives its stiffness: brace a corner that must not
    rack."""

    process = "none"
    material = "aluminium_6061"
    spec: BracketSpec = HBLFSN5

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = bracket(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        L, W, t = _plain(s.leg), _plain(s.width), _plain(s.thickness)
        self.leg_a = Box(L, W, t).at(L / 2, 0 * mm, 0 * mm)
        self.leg_b = Box(t, W, L).at(t / 2, 0 * mm, 0 * mm)
        mid = (t + L) / 2
        across = [0 * mm] if s.holes == 1 else [-W / 4, W / 4]
        made = clearance(s.screw, d=_plain(s.hole_d))
        self.inside_a = Datum.frame(at=(mid, 0 * mm, t), normal="+z")
        self.inside_b = Datum.frame(at=(t, 0 * mm, mid), normal="+x")
        self.holes_a = Holes(made, at=[xyz(x=mid, y=y) for y in across]).through(self.inside_a)
        self.holes_b = Holes(made, at=[xyz(y=y, z=mid) for y in across]).through(self.inside_b)
        self.face_a_frame = Datum.frame(at=(mid, 0 * mm, 0 * mm), normal="-z")
        self.face_b_frame = Datum.frame(at=(0 * mm, 0 * mm, mid), normal="-x")
        self.port("face_a", self.face_a_frame, hardware=s)
        self.port("face_b", self.face_b_frame)
        self.port("screws_a", self.holes_a, hardware=s.screw)
        self.port("screws_b", self.holes_b, hardware=s.screw)
```

- [ ] **Step 5: M8, the catalog section, 6063.** Apply:

```diff
--- a/src/aicad/catalog/data.py
+++ b/src/aicad/catalog/data.py
@@ -50,6 +50,9 @@
 M5 = Bolt(name="M5", d=5 * mm, head_d=8.5 * mm, head_h=5.0 * mm, nut_af=8.0 * mm, nut_h=4.7 * mm, pitch=0.8 * mm)
 # M6 (M2e Task 5, the VESA MIS-F screw): ISO 4762 head 10mm across, 6mm high; ISO 4032 nut 10mm across flats, 5.2mm.
 M6 = Bolt(name="M6", d=6 * mm, head_d=10.0 * mm, head_h=6.0 * mm, nut_af=10.0 * mm, nut_h=5.2 * mm, pitch=1.0 * mm)
+# M8 (R1, a 30-series extrusion's end tap, an M8 rubber mount): ISO 4762 head 13mm across, 8mm high; ISO 4032 nut
+# 13mm across flats, 6.8mm; ISO 261 coarse pitch 1.25mm; ISO 273 clearances 8.4/9/10mm; DIN 974-1's 15mm counterbore
+M8 = Bolt(name="M8", d=8 * mm, head_d=13.0 * mm, head_h=8.0 * mm, nut_af=13.0 * mm, nut_h=6.8 * mm, pitch=1.25 * mm)
 # #6-32 UNC (M2e Task 6, the US wall plate screw, `aicad.cards.nema_wd6`): an oval countersunk head, not a cap
 # screw. d 0.138in; head_d the head's largest, 0.279in (edge sharp), and head_h its countersunk side, 0.083in (the
 # raised oval adds to 0.128in in all): ASME B18.6.3's #6 oval head, per Torqbolt's table
@@ -88,7 +91,8 @@
 _MH = ("Machinery's Handbook counterbore diameters (AmesWeb): "
        "https://amesweb.info/Screws/Metric-Counterbore-Hole-Dimensions-Chart.aspx")
 COUNTERBORE = {"M2": (4.4 * mm, _MH), "M2_5": (5.4 * mm, _MH), "M3": (6.0 * mm, _DIN_974),
-               "M4": (8.0 * mm, _DIN_974), "M5": (10.0 * mm, _DIN_974), "M6": (11.0 * mm, _DIN_974)}
+               "M4": (8.0 * mm, _DIN_974), "M5": (10.0 * mm, _DIN_974), "M6": (11.0 * mm, _DIN_974),
+               "M8": (15.0 * mm, _DIN_974)}
 
 # ISO 273 clearance-hole diameters, fine/medium/coarse series, mapped to
 # close/normal/loose. mm, keyed by bolt name.
@@ -99,6 +103,7 @@
     "M4": {"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm},
     "M5": {"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm},
     "M6": {"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7.0 * mm},
+    "M8": {"close": 8.4 * mm, "normal": 9.0 * mm, "loose": 10.0 * mm},
     # #6-32 (3.505mm) has no ISO 273 row of its own: ISO-style, the nearest metric size's, M3.5 (fine 3.7, medium
     # 3.9, coarse 4.2mm; ISO 273's table, as Engineering Hardware gives it,
     # https://engineeringhardware.com/fastener/clearance-hole-sizes/). ASME B18.2.8's inch fits are looser.
@@ -255,7 +260,7 @@
                       source="Switchcraft 712A barrel jack: a 0.313in hole, panels up to 0.125in (Digi-Key); its "
                              "thread is unconfirmed: https://digikey.cn/en/products/detail/switchcraft-inc/712A/109407")
 
-ITEMS = [M2, M2_5, M3, M4, M5, M6, UNC6_32, UNC1_4_20, UNC3_8_16, M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT, M2_HEATSET,
+ITEMS = [M2, M2_5, M3, M4, M5, M6, M8, UNC6_32, UNC1_4_20, UNC3_8_16, M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT, M2_HEATSET,
          M2_5_HEATSET, M3_HEATSET, M4_HEATSET, BEARING_608, USB_C, *CONTACTS, *WOOD_SCREWS, D_SHAFT_6, SHAFT_1_4,
          PANEL_M8, PANEL_M12, JACK_712A]
 

--- a/src/aicad/catalog/__init__.py
+++ b/src/aicad/catalog/__init__.py
@@ -480,6 +480,7 @@
     KEYSTONE_5250,
     KEYSTONE_5251,
     M6,
+    M8,
     OVERMOLD_RANGES,
     UNC1_4_20,
     UNC3_8_16,
@@ -656,7 +660,7 @@
     "D_SHAFT_6", "JACK_712A", "M3_FLAT", "M4_FLAT", "M5_FLAT", "M6_FLAT", "PANEL_M8", "PANEL_M12", "SHAFT_1_4",
     "BEARING_608", "KEYSTONE_204", "KEYSTONE_209", "KEYSTONE_228", "KEYSTONE_238", "KEYSTONE_290", "KEYSTONE_291",
     "KEYSTONE_5240", "KEYSTONE_5241", "KEYSTONE_5250", "KEYSTONE_5251", "M2", "M2_5", "M2_5_HEATSET", "M2_HEATSET",
-    "M3", "M3_HEATSET", "M4", "M4_HEATSET", "M5", "M6", "UNC1_4_20", "UNC3_8_16", "UNC6_32", "USB_C", "WOOD_6", "WOOD_6_PAN", "WOOD_8",
+    "M3", "M3_HEATSET", "M4", "M4_HEATSET", "M5", "M6", "M8", "UNC1_4_20", "UNC3_8_16", "UNC6_32", "USB_C", "WOOD_6", "WOOD_6_PAN", "WOOD_8",
     "WOOD_8_PAN", "WOOD_10", "WOOD_10_PAN", "WOOD_12", "WOOD_12_PAN", "Bearing", "Bolt", "CatalogError", "Connector",
     "Contact", "Insert", "PanelPart", "Shaft", "WoodScrew", "all_items", "clearance", "clearance_table", "counterbore", "fit", "import_name", "insert_hole", "lookup",
 ]

--- a/src/aicad/structure/data.py
+++ b/src/aicad/structure/data.py
@@ -231,11 +231,13 @@
 
 @dataclass(frozen=True)
 class Metal:
-    """A metal on a frame's path (a steel rod, an aluminium extrusion): `e` and `yield_`, typical."""
+    """A metal on a frame's path (a steel rod, an aluminium extrusion): `e` and `yield_`, typical; `g` its shear
+    modulus where a maker gives it (R1: Hydro's 6063), else E/(2(1 + ν))."""
 
     name: str
     e: Sourced
     yield_: Sourced
+    g: Sourced | None = None
 
 
 METAL = {
@@ -244,6 +246,18 @@
     "aluminium_6061": Metal("aluminium_6061", sourced(69000 * MPA, METALS), sourced(276 * MPA, METALS)),
     "brass": Metal("brass", sourced(100000 * MPA, METALS), sourced(200 * MPA, METALS)),
 }
+
+
+def _extrusions() -> dict:
+    """R1: EN AW-6063 T5 (Hydro), under its own name and each extrusion's effective-density material."""
+    from aicad.parts.frame_data import ALUMINIUM_6063, EXTRUSIONS
+
+    e, y, g = ALUMINIUM_6063
+    names = ["aluminium_6063", *(spec.material for spec in EXTRUSIONS.values())]
+    return {n: Metal(n, e, y, g) for n in names}
+
+
+METAL.update(_extrusions())
 
 
 def material(name: str):

--- a/src/aicad/kernel/members.py
+++ b/src/aicad/kernel/members.py
@@ -173,8 +173,23 @@
     return [[Group(s, w, r) for r in rs] for (s, w, _), rs in zip(raw, regs)]
 
 
+def catalog_region(b: Built, sec: dict, axis, s: float):
+    """R1: a bought part's catalog section at station `s` along `axis` (world) as a `Section`: its own x and y the
+    section's axes (`ix` about x, `iy` about y), its centre on its own z axis, its outline its `w` x `h`, its J the
+    catalog's (kind "catalog")."""
+    from aicad.structure.sections import make
+
+    x, y, _ = own_axes(b)
+    o = np.asarray(b.to_world((0.0, 0.0, 0.0)), float)
+    c = o + (s - float(o @ axis)) * np.asarray(axis, float)
+    S = sec["iy"] * np.outer(x, x) + sec["ix"] * np.outer(y, y)  # ∫xx dA = Iy, ∫yy dA = Ix
+    w, h = sec["w"] / 2, sec["h"] / 2
+    edge = [c + p * x + q * y for p in (-w, 0.0, w) for q in (-h, 0.0, h) if (p, q) != (0.0, 0.0)]
+    return make(sec["area"], c, axis, S, "catalog", sec["j"], sec["area"], S, edge, 0)
+
+
 def build_member(frame: Frame, b: Built, e: float, attach, *, walls_t: float = 0.0, phi: float = 1.0,
-                 axis=None, n: int = SPAN_NODES) -> Member:
+                 axis=None, n: int = SPAN_NODES, g: float | None = None) -> Member:
     """`b` (a placed child) as frame members in `frame`: slice it (`walls_t` of walls over a core of stiffness share
     `phi`), group, link, chain. Each chain covers its stations' extent (to the part's faces at its ends); its nodes
     lie on its centroid line at its ends, at each attach point's height along it and about every span/n between;
@@ -182,8 +197,14 @@
     together by a rigid arm across their shared plane. `e` the modulus (MPa); `attach` the world points joints, loads
     and supports attach at."""
     axis = member_axis(b, attach) if axis is None else np.asarray(axis, float)
-    m = Member(uname(b) or b.part.path, b, axis, e, e / (2 * (1 + NU.value)))
-    raw = [(s, w, slice_regions(b.shape, axis, s, walls_t, phi)) for s, w in stations(b.shape, axis, n)]
+    m = Member(uname(b) or b.part.path, b, axis, e, g if g is not None else e / (2 * (1 + NU.value)))
+    catalog = getattr(b.part, "catalog_section", None)
+    if catalog is not None:  # R1: a bought extrusion is its catalog section: a slice would read its bore as closed
+        axis = own_axes(b)[2] * (1.0 if float(own_axes(b)[2] @ axis) >= 0 else -1.0)
+        m.axis = axis
+        raw = [(s, w, [catalog_region(b, catalog(), axis, s)]) for s, w in stations(b.shape, axis, n)]
+    else:
+        raw = [(s, w, slice_regions(b.shape, axis, s, walls_t, phi)) for s, w in stations(b.shape, axis, n)]
     m.slices = len(raw)
     m.groups = _group(raw, axis)
     links: dict = {}

--- a/src/aicad/kernel/frame_model.py
+++ b/src/aicad/kernel/frame_model.py
@@ -253,7 +253,8 @@
             decide = attach[p]
         axis = member_axis(b, decide)
         members[p] = build_member(frame, b, member_modulus(data, b.part, profile, axis, b), attach[p],
-                                  walls_t=walls_t, phi=phi, axis=axis)
+                                  walls_t=walls_t, phi=phi, axis=axis,
+                                  g=getattr(data, "g", None) and data.g.value)  # R1: a maker's G (Hydro's 6063)
     model = Model(frame, members)
     for (a, b), link in links.items():
         screwed = {id(c) for _, c in groups[(a, b)] if c is not None}

--- a/src/aicad/kernel/structure.py
+++ b/src/aicad/kernel/structure.py
@@ -1144,8 +1144,11 @@
         return ""
     kt = (f", x Kt {d.KT_HOLE.value:g} at a hole's edge ({d.cite(d.KT_HOLE.source)})" if st.kt > 1 else
           f"; Kt {d.KT_HOLE.value:g} at a hole's edge ({d.cite(d.KT_HOLE.source)}) where it has one")
+    # R1: a bought extrusion's section is its maker's catalogue's, its J labelled (typical: 0.1 of its smaller I)
+    how = ("the maker's catalogue section; J typical, 0.1 of its smaller I" if sec.kind == "catalog" else
+           "effective: walls round an infill core")
     return (f"section: A {record_text(Quantity(sec.area_eff, 'area'))}, I1 {sec.i1_eff:.3g}mm⁴, I2 {sec.i2_eff:.3g}mm⁴ "
-            f"(effective: walls round an infill core), J {sec.j:.3g}mm⁴ ({sec.kind}); von Mises of N/A + M·c/I and "
+            f"({how}), J {sec.j:.3g}mm⁴ ({sec.kind}); von Mises of N/A + M·c/I and "
             f"1.5V/A + T·t/J at the section's edge{kt}")
 
 
```

  and:
  - `src/aicad/catalog/__init__.py`, `all_items()`: `from aicad.parts.frame_data import ITEMS as FRAMES`, returning `[*ITEMS, *BOUGHT_IN, *DRIVES, *SCREWS, *FRAMES, *TOOLS]`.
  - `src/aicad/__init__.py`: `"M8"` after `"M6"` in the `aicad.catalog` names of `_LAZY` and in `__all__`.
  - `src/aicad/process.py`, at the end of `MATERIALS`:

```python
    # R1: effective densities of aicad.parts.Extrusion's envelopes (its outline less its slots' channels), so each
    # weighs Misumi's kg/m: mass per metre / that area (`ExtrusionSpec.body_area`); EN AW-6063's 2.70 is the metal's
    "extrusion_hfs5_2020": 1.953, "extrusion_hfs5_2040": 1.507, "extrusion_hfs5_2080": 1.323,
    "extrusion_hfs5_4040": 0.976, "extrusion_hfs6_3030": 1.331, "extrusion_hfs6_3060": 1.093,
    "aluminium_6063": 2.70,
```

  - `src/aicad/parts/__init__.py`: `from aicad.parts import frame_data  # R1: extrusions, T-nuts, brackets` and `from aicad.parts.frame_data import *  # noqa: F403` after the `tool_data` imports; `from aicad.parts.frame import Bracket, Extrusion, TNut` after `from aicad.parts.drives import Idler, Pulley`; `__all__` gains `"Bracket", "Extrusion", "TNut", "frame_data", *frame_data.__all__,`.

  `structure.data` imports `aicad.parts.frame_data` at load (`METAL.update(_extrusions())`): both are pure, and `aicad.parts` imports nothing of `aicad.structure`, so there is no cycle (check: `uv run python -c "import aicad.structure.data, aicad.parts"`).

- [ ] **Step 6: The pins.**
  - `tests/test_catalog.py`: `M8,` joins the `from aicad.catalog import (...)` list after `M6,`; the `aicad.parts` import gains `HNTT5_3, HNTT5_4, HNTT5_5, HNTT6_5, HNTT6_6`; the three rows become

```python
    # D1: and the lead screw's flange nut; R1 Task 2: and the ball nuts; R1 Task 5: M8 and the T-nuts
    ("nut", [M2, M2_5, M3, M4, M5, M6, M8, UNC6_32, UNC1_4_20, UNC3_8_16, T8, NUT_1204, NUT_1605, NUT_1610, NUT_2005,
             HNTT5_3, HNTT5_4, HNTT5_5, HNTT6_5, HNTT6_6]),
    # M2e Task 9: and wood screws; D1: and the lead screws and their nut (not the screwdrivers: whole words); R1 Task 2:
    # and the ball screws, their nuts and their support units; R1 Task 5: M8
    ("screw", [M2, M2_5, M3, M4, M5, M6, M8, UNC6_32, UNC1_4_20, UNC3_8_16, *WOOD_SCREWS, TR8X2, TR8X8, T8, SFU1204,
               SFU1605, SFU1610, SFU2005, NUT_1204, NUT_1605, NUT_1610, NUT_2005, BK10, BK12, BK15, BF10, BF12, BF15,
               FK10, FK12, FK15, FF10, FF12, FF15]),
    ("bolt", [M2, M2_5, M3, M4, M5, M6, M8, UNC6_32, UNC1_4_20, UNC3_8_16]),  # R1 Task 5: M8
```

  - `tests/test_project.py:373`: the bolts listed gain M8: `"expected a Bolt (M2, M2_5, M3, M4, M5, M6, M8, 6-32, 1/4-20, 3/8-16, M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT), got 'M7'"`, its comment "...; R1 Task 5: and M8".
  - `tests/test_process.py:151`: the set gains, after Task 4's spindles, `# R1 Task 5: EN AW-6063 and the extrusions' effective densities` and `"aluminium_6063", "extrusion_hfs5_2020", "extrusion_hfs5_2040", "extrusion_hfs5_2080", "extrusion_hfs5_4040", "extrusion_hfs6_3030", "extrusion_hfs6_3060"`.
  - `tests/test_process.py:215`: `# R1 Task 5: EN AW-6063 and the extrusions' materials join the list` and the message's start becomes `"unknown material 'unobtainium' (materials: abs, aluminium_6061, aluminium_6063, asa, brass, default, extrusion_hfs5_2020, extrusion_hfs5_2040, extrusion_hfs5_2080, extrusion_hfs5_4040, extrusion_hfs6_3030, extrusion_hfs6_3060, fr4, gt2_belt, hardboard, hdf, mdf, nylon, oak, "`.
  - `tests/cards/test_wood_screws.py:547`: the kinds become `("bolt", "flange_nut", "ball_nut", "t-nut")`, its comment "...; R1: and the ball nuts (Task 2) and the T-nuts (Task 5)".

- [ ] **Step 7: Run the tests.**

Run: `uv run pytest tests/parts/test_r1_frame.py tests/structure/test_r1_extrusion.py tests/test_catalog.py tests/test_project.py tests/test_process.py tests/cards/test_wood_screws.py tests/holes/test_catalog.py tests/layout/test_catalog_allow.py tests/structure/test_holds.py tests/structure/test_members.py tests/structure/test_materials.py tests/structure/test_frame.py tests/structure/test_a1_holds.py tests/test_meta.py -q`
Expected: PASS.

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/parts/frame_data.py src/aicad/parts/frame.py src/aicad/catalog/data.py src/aicad/catalog/__init__.py \
  src/aicad/__init__.py src/aicad/process.py src/aicad/parts/__init__.py src/aicad/structure/data.py \
  src/aicad/kernel/members.py src/aicad/kernel/frame_model.py src/aicad/kernel/structure.py \
  tests/parts/test_r1_frame.py tests/structure/test_r1_extrusion.py tests/test_catalog.py tests/test_project.py \
  tests/test_process.py tests/cards/test_wood_screws.py
git commit -m "R1 Task 5: Misumi T-slot extrusions (their catalog section in holds), T-nuts, brackets, M8, EN AW-6063

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 6: NEMA 23 by model, pull-out by supply, the brake; drives(supply=) (model: sonnet)

**Files:**
- Modify: `src/aicad/parts/drive_data.py` (`MotorTorque.curves`, `.twin`, `supplies()`, `at_supply()`; the NEMA 23 sources, `ROLL_OFF`, `_curve`, `_novanta`, `M2222_CURVES`, `M2231_CURVES`, `NEMA23_SHAPE`, `Nema23Model`, `_model`, `NEMA23_MODELS`, `nema23_model`; `__all__`).
- Modify: `src/aicad/parts/data.py` (`NemaSpec.model`, `.brake`, its name, part line and catalog line; `nema(..., model=, brake=)`, `_model23`; `_torque` for a declared NEMA 23; the six model constants in `ITEMS` and `__all__`), `src/aicad/parts/motors.py` (`Nema(..., model=, brake=)`).
- Modify: `src/aicad/kits/mech/sizing.py` (`Drives.supply`; `drives(..., supply=)`), `src/aicad/kernel/sizing.py` (`_given`, `_pullout(torque, rpm, supply)`, `_no_curve`, `_supply_fix`; `measure_drives` reads the supply).
- Create: `tests/parts/test_r1_nema23.py`, `tests/mech/test_r1_supply.py`.
- Edit (pin, R1: a declared NEMA 23 takes the lower of Novanta's curves and needs a supply, so MOONS' shape no longer applies to it; its own test is `tests/parts/test_r1_nema23.py`): `tests/mech/test_sizing.py:235`.
- Run also: `tests/mech/test_sizing.py`, `tests/mech/test_a1_sizing.py`, `tests/parts/test_data.py`, `tests/parts/test_drive_data.py`, `tests/parts/test_catalog.py`, `tests/test_catalog.py`, `tests/cards/test_nema_motor.py`.

**Interfaces:**
- *Consumes:* Task 1 (`NEMA23.screw`), the G2b torque chain (`kernel.sizing.measure_drives`, `MotorTorque`, `PULLOUT_SHAPE`).
- *Produces:* `MotorTorque.at_supply(rpm, supply) -> (fraction | None, volts | None, past: bool)`, `supplies()`; `Nema(23, model=...)`, `NemaSpec.brake`; `Drives.supply` (a float of volts, or None); `kernel.sizing._pullout(torque, speed_rpm, supply)`, `_no_curve(torque, speed_rpm, decl, drive)`, `_supply_fix(torque, decl)`. Task 8 restructures `measure_drives` into `_torque_rule` and keeps these calls.

Decisions 18 to 20 hold the why; Measured 1 the evidence (24V 75.3, 48V 169.4, 75V 470.6mN·m at 1500rpm on a 23HS22).

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_r1_nema23.py`:

```python
"""NEMA 23 by model and supply (R1 spec §2): the listed models with their holding torque, rotor inertia and pull-out
curves at 24, 45 and 75V (Novanta's, read to about ±10%; a model with no curve of its own its twin's), past the
curve as 1/speed (Gecko) to twice its last speed; a braked model; a declared NEMA 23 the lower of Novanta's curves."""
import pytest

from aicad import N, g, m, mm
from aicad.parts import Nema, PartError, data, drive_data as dd

CM2 = (10 * mm) ** 2


def test_the_models():
    m22 = dd.nema23_model("23HS22-2804S")
    assert m22.length.value == 56 and m22.torque.holding.to(N * m) == pytest.approx(1.2)
    assert m22.torque.rotor.source is dd.ROTOR_23_TYPICAL and m22.torque.twin == "M-2222-3.0"
    pkp = dd.nema23_model("PKP268D28M-L")
    assert pkp.brake.to(N * m) == pytest.approx(2.26) and pkp.brake.source is dd.BRAKE_TYPICAL
    assert dd.nema23_model("M-2231-3.0").torque.twin == "" and dd.nema23_model("M-2231-3.0").torque.source is \
        dd.NOVANTA_23
    with pytest.raises(PartError) as exc:
        dd.nema23_model("23HS45")
    assert "23HS22-2804S, 23HS30-2804S" in exc.value.message and "drives(..., supply=)" in exc.value.message


@pytest.mark.parametrize("supply, rpm, volts, mnm, past", [
    (24, 300, 24, 800.0, False),  # 68N·cm of the M-2222's 102 at 300rpm, x 1.2N·m
    (24, 1500, 24, 75.3, True),   # 8N·cm at 1200, then 1/speed: x 1200/1500
    (48, 1500, 45, 169.4, True),  # 48V reads the 45V curve: 18N·cm at 1200
    (75, 1500, 75, 470.6, True),
    (48, 600, 45, 670.6, False),
])
def test_the_23hs22_by_supply(supply, rpm, volts, mnm, past):
    t = dd.nema23_model("23HS22-2804S").torque
    fraction, curve, beyond = t.at_supply(rpm, supply)
    assert curve == volts and beyond is past
    assert fraction * 1200 == pytest.approx(mnm, abs=0.1)


@pytest.mark.parametrize("supply, rpm", [(None, 300), (12, 300), (48, 2500)])
def test_no_curve_without_a_supply_under_its_lowest_or_past_twice_its_last_speed(supply, rpm):
    fraction, _, _ = dd.nema23_model("23HS22-2804S").torque.at_supply(rpm, supply)
    assert fraction is None


def test_a_nema_17s_moons_curve_is_24v():
    t = data.nema(17).torque
    assert t.supplies() == (24.0,) and t.at_supply(300, 24)[1] == 24.0 and t.at_supply(300, 12)[0] is None
    assert t.at_supply(300, 48)[0] == t.pullout_at(300)


def test_a_motor_by_model_and_its_brake():
    motor = Nema(23, model="PKP268D28M-L")
    assert motor.spec.length.value == 112.5 and motor.spec.shaft.value == 8 and motor.spec.brake is not None
    assert motor.spec.part == 'Nema(23, model="PKP268D28M-L")' and motor.spec.name == "NEMA23 PKP268D28M-L"
    own = Nema(23, model="23HS22-2804S", brake=1.5 * N * m)
    assert own.spec.brake.to(N * m) == pytest.approx(1.5)
    with pytest.raises(PartError) as exc:
        Nema(17, model="23HS22-2804S")
    assert "models for NEMA 23 only" in exc.value.message


def test_a_declared_nema_23_takes_the_lower_of_novantas_curves():
    t = Nema(23, torque=1.26 * N * m, inertia=300 * g * CM2).spec.torque
    assert t.source is dd.NEMA23_SHAPE_SOURCE and t.supplies() == (24.0, 45.0, 75.0)
    fraction, volts, _ = t.at_supply(600, 48)
    assert volts == 45 and fraction == pytest.approx(min(57 / 102, 53 / 169))
```

  `tests/mech/test_r1_supply.py` (on G2b's belt axis, `tests/mech/test_sizing.py`'s `Axis`):

```python
"""drives(..., supply=) (R1 spec §3): a NEMA 23 reads its pull-out at the highest curve at or under the supply, past
1200rpm as 1/speed (Gecko) to 2400rpm; a NEMA 23 needs a supply; a NEMA 17's MOONS curves are 24V. On the G2b belt
axis of tests/mech/test_sizing.py (a 20T pulley: 200mm/s is 300rpm)."""
import pytest

from aicad import N, build, g, m, mm, s
from aicad.kits import mech
from aicad.parts import Nema
from tests.mech.test_sizing import Axis

CM2 = (10 * mm) ** 2


class Supplied(Axis):
    supply = None
    model = "23HS22-2804S"

    def motor_part(self):
        return Nema(23, model=self.model) if self.model else Nema(17, self.motor_length)

    def checks(self):
        yield mech.drives(self.motor, self.train(), accel=self.accel, speed=self.speed, friction=self.friction,
                          supply=self.supply)


def _drives(**attrs):
    result = build(type("S", (Supplied,), attrs)())
    return next(c for c in result.checks if c.name.startswith("drives"))


def _input(c, name):
    return next(i for i in c.inputs if i.name == name)


def test_a_nema_23_needs_its_supply():
    c = _drives()
    assert c.status == "fail" and "pull-out depends on its driver's supply: give it, drives(..., supply=48)" in \
        c.message and "24V, 45V, 75V" in c.message, c.message


@pytest.mark.parametrize("supply, fraction, words", [
    (24, 68 / 102, "M-2222-3.0's curve, its closest twin at 24V (for a 24V supply)"),
    (48, 76 / 102, "M-2222-3.0's curve, its closest twin at 45V (for a 48V supply)"),
])
def test_the_curve_at_or_under_the_supply(supply, fraction, words):
    c = _drives(supply=supply)
    assert c.status == "pass" and words in c.message, c.message
    assert _input(c, "pull-out").value == pytest.approx(fraction) and _input(c, "pull-out").provenance == "typical"
    assert _input(c, "supply").value == supply


def test_past_the_curve_as_one_over_speed_then_refused():
    c = _drives(supply=24, speed=1200 * mm / s, accel=200 * mm / s ** 2)  # 1800rpm
    assert _input(c, "pull-out").value == pytest.approx(8 / 102 * 1200 / 1800)
    assert "past 1200rpm as 1/speed (Gecko)" in c.message
    c = _drives(supply=24, speed=1700 * mm / s, accel=200 * mm / s ** 2)  # 2550rpm
    assert c.status == "fail" and "(read to 1200rpm, carried as 1/speed to 2400rpm): slow it" in c.message, c.message


def test_a_higher_supply_is_named_when_short_at_speed():
    c = _drives(supply=24, speed=1000 * mm / s, accel=3000 * mm / s ** 2)  # 1500rpm
    assert c.status == "fail" and "or a higher supply (45V: its pull-out holds to higher speeds)" in c.message, \
        c.message


def test_a_nema_17_reads_moons_24v_curve_at_24v_and_over():
    assert _drives(model="", supply=48).status == "pass"
    c = _drives(model="", supply=12)
    assert c.status == "fail" and "no pull-out curve at 12V or under" in c.message and "24V or more" in c.message


@pytest.mark.parametrize("supply", ["48V", 0, -12, True])
def test_a_supply_is_a_plain_positive_number_of_volts(supply):
    result = build(type("S", (Supplied,), {"supply": supply})())
    [c] = [c for c in result.checks if not c.passed]
    assert "supply is the driver's supply in volts, a plain number like 48 (supply=48)" in c.message, c.message
```

- [ ] **Step 2: Run them, see them fail.**

Run: `uv run pytest tests/parts/test_r1_nema23.py tests/mech/test_r1_supply.py -q`
Expected: FAIL (`module 'aicad.parts.drive_data' has no attribute 'nema23_model'`).

- [ ] **Step 3: The data and the motor.** Apply (the curves are Novanta's readings, `frame_motors_chains.md` §4 and the report's NEMA 23 table):

```diff
--- a/src/aicad/parts/drive_data.py
+++ b/src/aicad/parts/drive_data.py
@@ -745,7 +796,9 @@
 class MotorTorque:
     """A stepper's torque data: `holding` torque, `rotor` inertia, its winding (`current` A, `resistance` ohm,
     `inductance` mH: plain numbers), and `pullout`, ((rpm, fraction of holding), ...) at 24V and about 2A; `source`
-    the curve's."""
+    the curve's. R1: `curves`, ((volts, ((rpm, fraction), ...)), ...) a NEMA 23's pull-out by supply (Novanta's, read
+    by eye to about ±10%; a model with no curve of its own takes its closest electrical twin's, `twin`), past the
+    last speed falling as 1/speed (Gecko) to twice it."""
 
     holding: Quantity
     rotor: Quantity
@@ -754,10 +807,37 @@
     inductance: float | None
     pullout: tuple | None
     source: Source | None = None
+    curves: tuple = ()  # R1: ((volts, ((rpm, fraction), ...)), ...), lowest supply first
+    twin: str = ""  # R1: the model whose curves these are, when not its own
 
     def pullout_at(self, rpm_value: float) -> float | None:
         """The fraction of holding torque at `rpm_value`, linear between the table's speeds; None past its last."""
         return None if self.pullout is None else _pullout_at(self.pullout, rpm_value)
+
+    def supplies(self) -> tuple:
+        """The supplies (V) it has a curve for (R1: NEMA 23's 24, 45, 75; a NEMA 17's MOONS 24)."""
+        return tuple(v for v, _ in self.curves) if self.curves else ((24.0,) if self.pullout else ())
+
+    def at_supply(self, rpm_value: float, supply: float | None) -> tuple[float | None, float | None, bool]:
+        """`(fraction, the curve's volts, past its last speed)` at `rpm_value` on a `supply` (V): the curve of the
+        highest supply at or under it (torque rises with voltage: the conservative one); None when the motor has no
+        curve at or under it (or it needs a supply and none is given), or past twice the curve's last speed."""
+        if not self.curves:
+            if self.pullout is None or (supply is not None and supply < 24.0 - 1e-9):
+                return None, None, False
+            return self.pullout_at(rpm_value), 24.0, False
+        if supply is None:
+            return None, None, False
+        under = [(v, pts) for v, pts in self.curves if v <= supply + 1e-9]
+        if not under:
+            return None, None, False
+        volts, points = under[-1]
+        last = points[-1][0]
+        if rpm_value <= last + 1e-9:
+            return _pullout_at(points, rpm_value), volts, False
+        if rpm_value > ROLL_OFF.value * last + 1e-9:
+            return None, volts, True
+        return points[-1][1] * last / rpm_value, volts, True
 
     def available(self, speed: Quantity) -> Quantity | None:
         """The pull-out torque at `speed` (an angular speed), or None past the table."""
@@ -798,8 +878,102 @@
 
 
 def motor_torque(size: int, length: Quantity) -> MotorTorque | None:
-    """NEMA `size`'s torque data at body `length`, or None (only NEMA 17 at 34, 40 and 48mm have it)."""
+    """NEMA `size`'s torque data at body `length`, or None (only NEMA 17 at 34, 40 and 48mm have it; a NEMA 23's
+    comes with its model, `nema23_model`)."""
     return MOTOR_TORQUE.get((size, round(length.value)))
+
+
+# --- NEMA 23 by model and supply (R1 spec §2) ----------------------------------------------------------------------
+
+_NOVANTA = "https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2026/01/Nema23_motors_2022.pdf"
+NOVANTA_23 = Source("Novanta IMS NEMA 23 motors (2022)", "electrical tables; p. 3 speed-torque curves at 24, 45 and "
+                    "75V, read by eye at 300, 600 and 1200rpm, about ±10%", "maker", url=_NOVANTA,
+                    note="the drive conditions are not stated on the sheet")
+GECKO = Source("Geckodrive, step motor basics", "above the corner speed, torque falls roughly as 1/speed; doubling "
+               "the supply doubles the corner speed", "maker",
+               url="https://www.forum.linuxcnc.org/media/kunena/attachments/28339/Step_motor_basics.pdf",
+               note="R1: a curve read to 1200rpm is carried as 1/speed to twice that, then refused")
+STEPPERONLINE = Source("StepperOnline 23HS22-2804S and 23HS30-2804S (resellers' and the maker's titles)", "56mm, "
+                       "1.2 or 1.26N·m, 2.8A, 2.5mH; 76.5mm, 1.9 or 2.0N·m, 2.8A, 4.36mH, 500g·cm² (a search summary "
+                       "of its datasheet)", "typical",
+                       url="https://ozrobotics.com/shop/nema-23-bipolar-1-8deg-1-26nm-and-2-8a-with-4-wires/",
+                       note="the lower holding torque of the two listings is the value; omc-stepperonline.com was "
+                            "blocked")
+ORIENTAL_PKP = Source("Oriental Motor PKP268D28AA and PKP268D28M-L", "76mm, 2.26N·m, 2.8A, 4.4mH, 494g·cm²; with "
+                      "its power-off brake 112.5mm long, 640g·cm²", "maker",
+                      url="https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/38/"
+                          "PKP268D28M_2D00_L_2D00_StepperMotor.pdf")
+ROTOR_23_TYPICAL = Source("a 54 to 56mm NEMA 23's rotor inertia", "260g·cm² (Novanta M-2222-3.0)", "typical",
+                          url=_NOVANTA, note="assumed: the 23HS22-2804S's was not found")
+TWIN = Source("a NEMA 23 with no curve of its own", "its closest electrical twin's Novanta curve, as a fraction of "
+              "its holding torque", "typical", url=_NOVANTA,
+              note="assumed (R1 research): the 23HS22 (2.5mH) takes the M-2222-3.0's (2.6mH), the 76mm motors the "
+                   "M-2231-3.0's")
+BRAKE_TYPICAL = Source("a stepper's power-off brake", "its static torque taken as the motor's holding torque", "typical",
+                       note="assumed: the research read the PKP268D28M-L's length and inertia, not its brake's "
+                            "torque; give Nema(..., brake=) from your datasheet")
+NEMA23_SHAPE_SOURCE = Source("a NEMA 23 with no model", "the lower of Novanta's two curves at each speed and supply, "
+                             "as a fraction of holding", "typical", url=_NOVANTA,
+                             note="assumed: a declared holding torque with no curve of its own")
+ROLL_OFF = Factor(2.0, GECKO)  # a curve is carried past its last speed (1/speed) to this times it
+
+
+def _curve(f300, f600, f1200) -> tuple:
+    """A Novanta curve as fractions: flat below 300rpm (no reading under it), linear between readings."""
+    return ((0, f300), (300, f300), (600, f600), (1200, f1200))
+
+
+def _novanta(holding, readings) -> tuple:
+    """`readings` {volts: (N·cm at 300, 600, 1200rpm)} as fractions of `holding` (N·m)."""
+    return tuple((float(v), _curve(*(r / 100 / holding for r in pts))) for v, pts in sorted(readings.items()))
+
+
+M2222_CURVES = _novanta(1.02, {24: (68, 28, 8), 45: (76, 57, 18), 75: (84, 77, 50)})
+M2231_CURVES = _novanta(1.69, {24: (74, 29, 18), 45: (106, 53, 36), 75: (135, 106, 54)})
+NEMA23_SHAPE = tuple((v, tuple((r, min(fa, fb)) for (r, fa), (_, fb) in zip(a, b)))
+                     for (v, a), (_, b) in zip(M2222_CURVES, M2231_CURVES))
+
+
+@dataclass(frozen=True)
+class Nema23Model:
+    """A NEMA 23 catalogue motor (R1): `length` its body's, `shaft`, its `torque` (holding, rotor, winding and its
+    pull-out curves by supply), `brake` its power-off brake's static torque (None: none)."""
+
+    name: str
+    length: Quantity
+    shaft: Quantity
+    torque: MotorTorque
+    brake: Quantity | None = None
+
+
+def _model(name, length, shaft, holding, amps, ohm, mh, rotor, src, rotor_src, curves, twin="", brake=False):
+    curve_src = NOVANTA_23 if not twin else TWIN
+    torque = MotorTorque(sourced(holding * N * m, src), sourced(rotor * g * CM2, rotor_src), amps, ohm, mh, None,
+                         curve_src, curves=curves, twin=twin)
+    return Nema23Model(name, sourced(length * mm, src), sourced(shaft * mm, src), torque,
+                       sourced(holding * N * m, BRAKE_TYPICAL) if brake else None)
+
+
+NEMA23_MODELS = {m.name: m for m in (
+    _model("23HS22-2804S", 56, 6.35, 1.2, 2.8, 0.9, 2.5, 260, STEPPERONLINE, ROTOR_23_TYPICAL, M2222_CURVES,
+           "M-2222-3.0"),
+    _model("23HS30-2804S", 76.5, 6.35, 1.9, 2.8, 1.17, 4.36, 500, STEPPERONLINE, STEPPERONLINE, M2231_CURVES,
+           "M-2231-3.0"),
+    _model("PKP268D28AA", 76, 8, 2.26, 2.8, 1.23, 4.4, 494, ORIENTAL_PKP, ORIENTAL_PKP, M2231_CURVES, "M-2231-3.0"),
+    _model("PKP268D28M-L", 112.5, 8, 2.26, 2.8, 1.23, 4.4, 640, ORIENTAL_PKP, ORIENTAL_PKP, M2231_CURVES,
+           "M-2231-3.0", brake=True),
+    _model("M-2222-3.0", 54, 6.35, 1.02, 3.0, 0.85, 2.6, 260, NOVANTA_23, NOVANTA_23, M2222_CURVES),
+    _model("M-2231-3.0", 76, 6.35, 1.69, 3.0, 0.95, 3.36, 460, NOVANTA_23, NOVANTA_23, M2231_CURVES),
+)}
+
+
+def nema23_model(name: str) -> Nema23Model:
+    found = NEMA23_MODELS.get(name.strip().upper()) if isinstance(name, str) else None
+    if found is None:
+        _refuse("Nema(23) model", name, "NEMA 23 models " + ", ".join(NEMA23_MODELS),
+                "Nema(23, torque=1.26*N*m, inertia=260*g*cm**2) from your datasheet (it then takes the lower of "
+                "Novanta's two curves: give drives(..., supply=))")
+    return found
 
 
 # --- sizing constants -------------------------------------------------------------------------------------------------

--- a/src/aicad/parts/data.py
+++ b/src/aicad/parts/data.py
@@ -221,10 +246,12 @@
     flange_t: Quantity | None = None
     source: str = field(default="", compare=False)
     torque: object = None  # a drive_data.MotorTorque, or None
+    model: str = ""  # R1: a NEMA 23's catalogue model (drive_data.NEMA23_MODELS)
+    brake: Quantity | None = None  # R1: a power-off brake's static torque (None: none)
 
     @property
     def name(self) -> str:
-        return f"NEMA{self.size}"
+        return f"NEMA{self.size}" + (f" {self.model}" if self.model else "")
 
     @property
     def words(self) -> tuple[str, ...]:
@@ -232,6 +259,8 @@
 
     @property
     def part(self) -> str:
+        if self.model:
+            return f'Nema({self.size}, model="{self.model}")'
         return f"Nema({self.size}, length={self.length.value:g}*mm)"
 
     def pattern(self) -> list[tuple[Quantity, Quantity]]:
@@ -243,6 +272,11 @@
         out = {"lengths": "/".join(f"{x.value:g}" for x in self.lengths) + "mm", "screw": self.screw.name}
         if self.torque is not None:
             out["holding"] = f"{self.torque.holding}"
+            if self.torque.curves:
+                out["supplies"] = "/".join(f"{v:g}" for v in self.torque.supplies()) + "V" + (
+                    f" ({self.torque.twin}'s curves)" if self.torque.twin else "")
+        if self.brake is not None:
+            out["brake"] = f"{self.brake}"
         return out
 
 
@@ -258,20 +292,42 @@
 
 
 def nema(size: int = 17, length: Quantity | None = None, torque: Quantity | None = None,
-         inertia: Quantity | None = None) -> NemaSpec:
+         inertia: Quantity | None = None, *, model: str | None = None, brake: Quantity | None = None) -> NemaSpec:
     """A NEMA 14, 17 or 23 stepper of body `length` (one of the drawings' families; default 36, 40 and 55mm): at its
     default length the module's `NEMA14`, `NEMA17` or `NEMA23` itself. `torque` (holding, N·m) and `inertia` (rotor,
-    g·cm²) from your motor's datasheet replace the table's (G2b: NEMA 17 at 34, 40 and 48mm has one)."""
-    spec = _nema(size, length)
+    g·cm²) from your motor's datasheet replace the table's (G2b: NEMA 17 at 34, 40 and 48mm has one). R1: a NEMA 23
+    `model` ("23HS22-2804S", ...: `drive_data.NEMA23_MODELS`) brings its length, shaft, torque and pull-out curves by
+    supply (and a braked model its brake); `brake` a power-off brake's static torque from your datasheet."""
+    if model is not None:
+        spec = _model23(size, model)
+    else:
+        spec = _nema(size, length)
+    if brake is not None:
+        spec = dataclasses.replace(spec, brake=require(brake, "torque", "Nema brake", caller_source()))
     if torque is not None or inertia is not None:
         return dataclasses.replace(spec, torque=_torque(spec, torque, inertia))
+    if model is not None or brake is not None:
+        return spec
     constant = _NEMA.get(size) if isinstance(size, int) else None
     return constant if constant is not None and spec == constant else spec
 
 
+def _model23(size, model) -> NemaSpec:
+    """A NEMA 23 catalogue model's spec (R1): NEMA 23's face, the model's length, shaft, torque and brake."""
+    from aicad.parts.drive_data import nema23_model
+
+    if size != 23:
+        _refuse("Nema model", model, "models for NEMA 23 only", f"Nema({size}, length=...)")
+    m = nema23_model(model)
+    base = _nema(23, None)
+    return dataclasses.replace(base, length=m.length, lengths=(m.length,), shaft=m.shaft, torque=m.torque,
+                               model=m.name, brake=m.brake)
+
+
 def _torque(spec, torque, inertia):
-    """The motor's torque data (G2b): NEMA 17's table by length, the user's datasheet values replacing it."""
-    from aicad.parts.drive_data import MotorTorque
+    """The motor's torque data (G2b): NEMA 17's table by length, the user's datasheet values replacing it; a NEMA 23
+    of no model the lower of Novanta's two curves (R1), a supply then needed."""
+    from aicad.parts.drive_data import NEMA23_SHAPE, NEMA23_SHAPE_SOURCE, MotorTorque
 
     table = spec.torque
     source = caller_source()
@@ -282,8 +338,11 @@
     if holding is None or rotor is None:
         _refuse(f"Nema({spec.size}) torque data", f"{spec.length}", "torque data for NEMA 17 at 34, 40 and 48mm",
                 "give both: Nema(23, torque=1.26*N*m, inertia=300*g*cm**2) from your motor's datasheet")
+    if table is None and spec.size == 23:  # R1: no curve of its own: Novanta's lower, by supply
+        return MotorTorque(holding, rotor, None, None, None, None, NEMA23_SHAPE_SOURCE, curves=NEMA23_SHAPE)
     return MotorTorque(holding, rotor, *((table.current, table.resistance, table.inductance, table.pullout,
-                                          table.source) if table is not None else (None,) * 5))
+                                          table.source) if table is not None else (None,) * 5),
+                       **({"curves": table.curves, "twin": table.twin} if table is not None else {}))
 
 
 _NEMA: dict[int, NemaSpec] = {}

--- a/src/aicad/parts/motors.py
+++ b/src/aicad/parts/motors.py
@@ -34,9 +34,9 @@
     material = "stepper_motor"
     spec: NemaSpec = nema(17)
 
-    def __init__(self, size=None, length=None, torque=None, inertia=None, **params):
-        if size is not None or length is not None or torque is not None or inertia is not None:
-            params["spec"] = nema(17 if size is None else size, length, torque, inertia)
+    def __init__(self, size=None, length=None, torque=None, inertia=None, *, model=None, brake=None, **params):
+        if any(v is not None for v in (size, length, torque, inertia, model, brake)):
+            params["spec"] = nema(17 if size is None else size, length, torque, inertia, model=model, brake=brake)
         super().__init__(**params)
 
     def build(self):

--- a/src/aicad/kernel/sizing.py
+++ b/src/aicad/kernel/sizing.py
@@ -113,16 +130,30 @@
     from aicad.cards._core import Source
 
     source = getattr(q, "source", None)
-    if isinstance(source, Source):
-        return Input(name, q, "datasheet", str(source))
+    if isinstance(source, Source):  # R1: a typical value (a braked model's brake, a rotor not found) says so
+        return Input(name, q, "typical" if source.kind == "typical" else "datasheet", str(source))
     return Input(name, q, "declared", f"Nema(..., {how}=)")
 
 
-def _pullout(torque, speed_rpm: float) -> tuple[float | None, Input | None, str]:
-    """`(fraction, its input, its words)`: the motor's own curve (MOONS', when its holding torque is the table's),
-    else MOONS' curve shape scaled by its holding torque, typical (`drive_data.PULLOUT_SHAPE`)."""
+def _pullout(torque, speed_rpm: float, supply: float | None = None) -> tuple[float | None, Input | None, str]:
+    """`(fraction, its input, its words)`: R1, a motor with curves by supply (a NEMA 23: Novanta's, or its twin's)
+    at the highest supply it has a curve for at or under `supply`, past its last speed as 1/speed (Gecko); the motor's
+    own MOONS curve (24V, when its holding torque is the table's), else MOONS' curve shape scaled by its holding
+    torque, typical (`drive_data.PULLOUT_SHAPE`)."""
     from aicad.cards._core import Source
 
+    if torque.curves:
+        fraction, volts, past = torque.at_supply(speed_rpm, supply)
+        if fraction is None:
+            return None, None, ""
+        whose = (f"{torque.twin}'s curve, its closest twin" if torque.twin else
+                 "the lower of Novanta's two curves" if torque.source is dd.NEMA23_SHAPE_SOURCE else "Novanta's curve")
+        words = (f"{whose} at {volts:g}V (for a {supply:g}V supply)" + (", past 1200rpm as 1/speed (Gecko)" if past
+                                                                        else ""))
+        return fraction, Input("pull-out", fraction, "datasheet" if not torque.twin else "typical",
+                               str(torque.source)), words
+    if supply is not None and supply < 24.0 - 1e-9:  # R1: MOONS' curves are 24V
+        return None, None, ""
     if torque.pullout is not None and isinstance(getattr(torque.holding, "source", None), Source):
         fraction = torque.pullout_at(speed_rpm)
         words = f"MOONS 2013, 24V, {torque.current:g}A"
```

  and:
  - `drive_data.py`'s `__all__` gains `"NEMA23_MODELS", "NEMA23_SHAPE", "Nema23Model", "nema23_model", "M2222_CURVES", "M2231_CURVES", "ROLL_OFF",`.
  - `data.py`, after `_NEMA.update({14: NEMA14, 17: NEMA17, 23: NEMA23})`:

```python
# R1: NEMA 23 catalogue models, with their pull-out curves by supply (drive_data.NEMA23_MODELS)
NEMA23_23HS22, NEMA23_23HS30, NEMA23_PKP268, NEMA23_PKP268_BRAKE, NEMA23_M_2222, NEMA23_M_2231 = (
    nema(23, model=name) for name in ("23HS22-2804S", "23HS30-2804S", "PKP268D28AA", "PKP268D28M-L", "M-2222-3.0",
                                      "M-2231-3.0"))
NEMA23_MODEL_ITEMS = (NEMA23_23HS22, NEMA23_23HS30, NEMA23_PKP268, NEMA23_PKP268_BRAKE, NEMA23_M_2222,
                      NEMA23_M_2231)
```

    `ITEMS` takes `*NEMA23_MODEL_ITEMS` after `NEMA23`; `__all__` gains `"NEMA23_23HS22", "NEMA23_23HS30", "NEMA23_PKP268", "NEMA23_PKP268_BRAKE", "NEMA23_M_2222", "NEMA23_M_2231"` after `"NEMA23"`. (Not `NEMA23_M2222`: `aicad catalog m2` would find it among the M2 screws.)

- [ ] **Step 4: The declaration.** `src/aicad/kits/mech/sizing.py`: `Drives` gains `supply: float | None = None` after `load`, its docstring "R1: `supply` (volts, or None)"; `drives(...)` takes `supply=None` before `name`, validates it after `friction`

```python
    if supply is not None and (isinstance(supply, bool) or not isinstance(supply, (int, float)) or not supply > 0):
        raise _bad(f"drives supply is the driver's supply in volts, a plain number like 48 (supply=48), got "
                   f"{value_text(supply)}", source)
```

  and passes `None if supply is None else float(supply)` as the `Drives`' `supply`; its docstring gains "R1: `supply` the motor driver's supply in volts, a plain number (`supply=48`): the pull-out curve of the highest supply the motor has a curve for at or under it (a NEMA 23 needs one; a NEMA 17's MOONS curves are 24V)."

- [ ] **Step 5: The kernel.** `src/aicad/kernel/sizing.py` (the diff above brings `_given` and `_pullout`); add after `measure_drives`:

```python
def _no_curve(torque, speed_rpm: float, decl, drive) -> str:
    """Why no pull-out torque is read (R1): no supply given to a motor with curves by supply, a supply under its
    lowest curve, or a speed past its curve."""
    if torque.curves and decl.supply is None:
        return (f"{decl.motor.path}'s pull-out depends on its driver's supply: give it, drives(..., supply=48) (its "
                f"curves: {', '.join(f'{v:g}V' for v in torque.supplies())})")
    supplies = torque.supplies()
    if decl.supply is not None and supplies and decl.supply < supplies[0] - 1e-9:
        return (f"no pull-out curve at {decl.supply:g}V or under for {decl.motor.path} (its curves: "
                f"{', '.join(f'{v:g}V' for v in supplies)}): a supply of {supplies[0]:g}V or more")
    if not torque.curves:
        return (f"{speed_rpm:.0f}rpm ({decl.speed} on the {drive.what}) is past MOONS' pull-out curve (1800rpm, 24V): "
                f"slow it, or {drive.slower}")
    return (f"{speed_rpm:.0f}rpm ({decl.speed} on the {drive.what}) is past {decl.motor.path}'s pull-out curve "
            f"(read to 1200rpm, carried as 1/speed to 2400rpm): slow it, or {drive.slower}")


def _supply_fix(torque, decl) -> str:
    """A NEMA 23's short torque at speed: a higher supply, when it has a higher curve (R1)."""
    higher = [v for v in torque.supplies() if decl.supply is not None and v > decl.supply + 1e-9]
    return f", or a higher supply ({higher[0]:g}V: its pull-out holds to higher speeds)" if higher else ""
```

  and in `measure_drives`:
  - the no-torque message reads `f"... has no torque data in aicad.parts (NEMA 17 at 34, 40 and 48mm; NEMA 23 by model, Nema(23, model=\"23HS22-2804S\")): give its datasheet's, Nema(..., torque=0.45*N*m, inertia=57*g*cm**2)"`;
  - `fraction, out_input, curve = _pullout(torque, speed_rpm, decl.supply)`;
  - `inputs` gains `*([Input("supply", decl.supply, "declared", "drives(..., supply=)")] if decl.supply is not None else []),` before the pull-out's input;
  - `if fraction is None: return _result(node, decl, FAIL, _no_curve(torque, speed_rpm, decl, drive), inputs=inputs)` (its MOONS wording kept for a NEMA 17: `tests/mech/test_sizing.py::test_drives_fails` pins it);
  - the short failure's text is `f"{head}: short; {drive.short}{_supply_fix(torque, decl)}{inertia}{tail}"`.

- [ ] **Step 6: The pin.** `tests/mech/test_sizing.py:235`: the `Nema(23, torque=..., inertia=...)` case leaves `test_a_motor_with_no_curve_of_its_own_takes_moons_shape_not_a_flat_fraction`'s parameters:

```python
@pytest.mark.parametrize("motor", [
    lambda: Nema(17, 40 * mm, torque=0.48 * N * 1000 * mm),  # a datasheet's torque: the table's curve is not its
    # R1: a declared NEMA 23 takes the lower of Novanta's curves by supply (tests/parts/test_r1_nema23.py)
])
```

- [ ] **Step 7: Run the tests.**

Run: `uv run pytest tests/parts/test_r1_nema23.py tests/mech/test_r1_supply.py tests/mech/test_sizing.py tests/mech/test_a1_sizing.py tests/parts/test_data.py tests/parts/test_drive_data.py tests/parts/test_catalog.py tests/test_catalog.py tests/cards/test_nema_motor.py -q`
Expected: PASS.

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/parts/drive_data.py src/aicad/parts/data.py src/aicad/parts/motors.py src/aicad/kits/mech/sizing.py \
  src/aicad/kernel/sizing.py tests/parts/test_r1_nema23.py tests/mech/test_r1_supply.py tests/mech/test_sizing.py
git commit -m "R1 Task 6: NEMA 23 by model with Novanta's pull-out curves by supply and a brake; drives(supply=)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 7: cutting_force (model: haiku)

**Files:**
- Create: `src/aicad/parts/cutting.py`.
- Modify: `src/aicad/parts/__init__.py` (`from aicad.parts.cutting import cutting_force`; `"cutting_force"` in `__all__`).
- Create: `tests/parts/test_r1_cutting.py`.
- Run also: `tests/test_meta.py`, `tests/test_errors.py`, `tests/test_message_values.py`.

**Interfaces:**
- *Consumes:* Task 4's `EndMillSpec` (`d`, `flutes`), `ToolSpec` (`power_out`, `rpm_max`, `name`); `drive_data.Factor`.
- *Produces:* `cutting_force(material, cutter, *, fz, ap, ae, spindle=None, rpm=None, kc=None) -> Cut` (`ft`, `feed`, `across`, `axial`: forces; `kc` N/mm²; `hm` mm or None; `cap` a force or None; `str(cut)` the working). Task 11 states its force from it; Task 12's help prints its table.

Decision 21 holds the why; Measured 1 the evidence (the research's six cuts and Sienci's maple).

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_r1_cutting.py`:

```python
"""cutting_force (R1 spec §4, §7): the mean tangential force F̄t = kc·ap·ae·fz·z/(π·D) (Sandvik), kc by Kienzle for
6061 and by unit power for wood and plastics, its slot means, its coefficient's source and spread, the spindle's power
cap; no default force. The research's table, row by row."""
import pytest

from aicad import N, mm, rpm
from aicad.core.graph import ModelError
from aicad.core.units import Quantity
from aicad.parts import EndMill, cutting, cutting_force, tool_data as td

C6_2 = td.EndMillSpec("MY_6MM_2F", 6 * mm, 6 * mm, 20 * mm, 50 * mm, 2)  # the research's 6mm two-flute
C6_1 = td.EndMillSpec("MY_6MM_1F", 6 * mm, 6 * mm, 20 * mm, 50 * mm, 1)  # and single flute


@pytest.mark.parametrize("material, cutter, fz, ap, ae, kc, ft", [
    ("aluminium_6061", td.C3D_274Z, 0.025, 0.3, 3.175, 985, 2.35),  # 1/8in single flute, slot
    ("aluminium_6061", C6_2, 0.03, 0.5, 6, 941, 8.99),               # slot
    ("aluminium_6061", C6_2, 0.03, 6, 0.6, 1126, 12.91),             # adaptive
    ("pmma", C6_1, 0.1, 2, 6, 273, 17.38),                          # slot (PMMA with the hardwoods: assumed)
    ("hardwood", td.C3D_251, 0.05, 3, 6.35, 273, 26.07),             # 1/4in two-flute, slot
    ("mdf", td.C3D_251, 0.1, 6, 6.35, 91, 34.76),                    # slot 1xD deep
])
def test_the_research_table(material, cutter, fz, ap, ae, kc, ft):
    """The research's six cuts (its table), each F̄t = kc·ap·ae·fz·z/(π·D) with kc by Kienzle (6061) or unit power."""
    cut = cutting_force(material, cutter, fz=fz * mm, ap=ap * mm, ae=ae * mm)
    assert cut.kc == pytest.approx(kc, abs=1) and cut.ft.to(N) == pytest.approx(ft, abs=0.01), str(cut)


def test_sienci_s_maple_slot():
    """Sienci's maple (the only measured hobby force): a 1/4in two-flute, 0.103mm a tooth, 2mm deep, slotting: F̄t about
    36N; its mean along the feed (π/4)·0.5·F̄t about 14N, against Sienci's 10 to 15N."""
    cut = cutting_force("hardwood", td.C3D_251, fz=0.103 * mm, ap=2 * mm, ae=6.35 * mm)
    assert cut.ft.to(N) == pytest.approx(35.80, abs=0.01) and cut.feed.to(N) == pytest.approx(14.06, abs=0.01)


def test_the_cut_names_its_coefficient_source_and_spread():
    cut = cutting_force("aluminium_6061", C6_2, fz=0.03 * mm, ap=0.5 * mm, ae=6 * mm)
    text = str(cut)
    assert "Kienzle kc1.1 350N/mm²" in text and "spread ±35%" in text and "state the force you design to" in text
    assert cut.hm == pytest.approx(2 * 0.03 * 6 / (6 * 3.14159265), rel=1e-6)  # a slot: φe = π
    assert cut.across.to(N) == pytest.approx(3.14159265 / 4 * cut.ft.to(N), rel=1e-6)
    assert cut.axial.to(N) == pytest.approx(0.3 * cut.ft.to(N), rel=1e-6)
    assert cutting.KIENZLE_AL.kind == "public" and cutting.PLASTICS_ASSUMED.note.startswith("assumed")


def test_the_spindles_power_caps_the_force():
    """A 52mm DC spindle's 190W at the cutter, 6mm at 12,000rpm (3.77m/s): at most about 50N."""
    cut = cutting_force("hardwood", C6_2, fz=0.1 * mm, ap=8 * mm, ae=6 * mm, spindle=td.DC52_500W, rpm=12000 * rpm)
    assert cut.cap.to(N) == pytest.approx(190 / (3.14159265 * 0.006 * 200), rel=1e-6)
    assert "DC52_500W's 190W at the cutter caps F̄t at 50.4N at 12000rpm" in str(cut)
    heavy = cutting_force("hardwood", C6_2, fz=0.2 * mm, ap=12 * mm, ae=6 * mm, spindle=td.DC52_500W)
    assert "the spindle stalls: a lighter cut" in str(heavy)


def test_an_endmill_part_is_its_spec_and_a_coefficient_of_your_own():
    part = EndMill("C3D_201")
    a = cutting_force("hardwood", part, fz=0.1 * mm, ap=4 * mm, ae=6 * mm)
    b = cutting_force("hardwood", td.C3D_201, fz=0.1 * mm, ap=4 * mm, ae=6 * mm)
    assert a.ft == b.ft
    own = cutting_force("walnut", C6_2, fz=0.1 * mm, ap=4 * mm, ae=6 * mm, kc=Quantity(300, "stress"))
    assert own.kc == 300 and "your kc" in str(own)


@pytest.mark.parametrize("call, words", [
    (lambda: cutting_force("walnut", C6_2, fz=0.1 * mm, ap=4 * mm, ae=6 * mm), "aicad has aluminium_6061, hardwood"),
    (lambda: cutting_force("hardwood", C6_2, fz=0.1 * mm, ap=4 * mm, ae=7 * mm), "at most the cutter's 6mm"),
    (lambda: cutting_force("hardwood", "C3D_201", fz=0.1 * mm, ap=4 * mm, ae=6 * mm), "cutter is an EndMill"),
])
def test_refusals_name_the_fix(call, words):
    with pytest.raises(ModelError) as exc:
        call()
    assert words in exc.value.message, exc.value.message
```

- [ ] **Step 2: Run them, see them fail.**

Run: `uv run pytest tests/parts/test_r1_cutting.py -q`
Expected: FAIL (`cannot import name 'cutting' from 'aicad.parts'`).

- [ ] **Step 3: Implement.** `src/aicad/parts/cutting.py` (Sandvik's formulas, Kienzle's 6061 constants, Shapeoko's unit power, the slot averages; `cutting_forces_and_stiffness.md` and the report's first section):

```python
"""Cutting forces at the tool tip (R1 spec §4): `cutting_force(material, cutter, fz=, ap=, ae=)`, the mean
tangential force a cut puts on the cutter, F̄t = kc·ap·ae·fz·z/(π·D) (Sandvik's net power over the cutting speed:
it does not depend on the spindle's speed), with kc by Kienzle (aluminium: kc1.1·hm^-mc at the mean chip thickness)
or by unit power (wood, MDF, plastics: Shapeoko's K-factors as N/mm²), and its components averaged over a slot
(along the feed (π/4)·0.5·F̄t, across it (π/4)·F̄t, axial 0.3·F̄t). It prints the coefficient's source and spread;
there is no default force: the agent states the force it designs to (`aicad help cutting`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, require, value_text
from aicad.core.units import rpm as RPM
from aicad.errors import caller_source
from aicad.parts.drive_data import Factor

SANDVIK = Source("Sandvik Coromant, milling formulas", "net power Pc = ae·ap·vf·kc/(60·10⁶) kW, vf = fz·n·z: so "
                 "F̄t = Pc/vc = kc·ap·ae·fz·z/(π·D); hm = 2·fz·ae/(D·φe), φe = arccos(1 - 2·ae/D)", "maker",
                 url="https://cdn.sandvik.coromant.com/files/sitecollectiondocuments/services/metal-cutting-e-learning/"
                     "formulas-and-definitions/formulas-and-deinitions-for-milling-metric-enu.pdf")
KIENZLE_AL = Source("Kienzle's specific cutting force for aluminium", "kc1.1 350N/mm², mc 0.25 (Wikipedia, citing "
                    "Abellán-Nebot et al. 2025)", "public",
                    url="https://en.wikipedia.org/wiki/Cutting_force_%28machining%29",
                    note="Rubeo and Schmitz's 6061-T6 dynamometer: 1422 to 620N/mm² at fz 0.05 to 0.25mm, within "
                         "±35% of it")
SHAPEOKO_K = Source("Shapeoko CNC A to Z, feeds and speeds basics", "K-factors in in³/min per hp: about 10 for "
                    "hardwoods and plastics, 30 for softwoods and MDF; 1hp per in³/min is 2.73J/mm³, so kc 273 and "
                    "91N/mm²", "typical",
                    url="https://shapeokoenthusiasts.gitbook.io/shapeoko-cnc-a-to-z/feeds-and-speeds-basics",
                    note="the classical wood coefficients miss experiments by 40% and sometimes over 100% (Porankiewicz "
                         "2011, Mandić 2015)")
PLASTICS_ASSUMED = Source("a plastic's specific cutting force", "PMMA and PC with the hardwoods at 273N/mm², HDPE "
                          "150N/mm²", "typical",
                          note="assumed (R1 research): no sourced coefficient for PMMA, PC or HDPE")
SLOT_AVERAGE = Source("the slot's mean forces", "along the feed (π/4)·(Krc/Ktc)·F̄t, across it (π/4)·F̄t; Krc/Ktc "
                      "0.5 and Kac/Ktc 0.3 (the research's design ratios, from Rubeo and Schmitz's 6061: knc/ktc 0.52 "
                      "to 0.68, kac/ktc 0.20 to 0.39)", "typical",
                      url="https://mtrc.utk.edu/wp-content/uploads/sites/45/2019/09/mechanistic_force_model_comparison.pdf",
                      note="derived: in wood the radial force turns negative for a sharp tool (Porankiewicz 2011)")
RADIAL, AXIAL = Factor(0.5, SLOT_AVERAGE), Factor(0.3, SLOT_AVERAGE)
DESIGN_POINTS = Source("design points for a hobby router's cutting force", "10N finishing, 25 to 30N wood roughing "
                       "with 1/4in tools, 50N aggressive", "typical",
                       url="https://sienci.com/wp-content/uploads/2022/09/Stiffness-Rating-with-Commentary.pdf",
                       note="the R1 research's: Sienci measured 10 to 15N along the feed slotting maple")


@dataclass(frozen=True)
class CutMaterial:
    """A material's specific cutting force: Kienzle's `kc11` and `mc` (a metal), or a flat `kc` (unit power), with
    its `source` and its spread `band` (± a fraction)."""

    name: str
    kc11: float | None
    mc: float | None
    kc: float | None
    source: Source
    band: float


CUT_MATERIALS = {
    "aluminium_6061": CutMaterial("aluminium_6061", 350.0, 0.25, None, KIENZLE_AL, 0.35),
    "hardwood": CutMaterial("hardwood", None, None, 2730 / 10, SHAPEOKO_K, 0.4),
    "plywood": CutMaterial("plywood", None, None, 2730 / 10, SHAPEOKO_K, 0.4),
    "oak": CutMaterial("oak", None, None, 2730 / 10, SHAPEOKO_K, 0.4),
    "softwood": CutMaterial("softwood", None, None, 2730 / 30, SHAPEOKO_K, 0.4),
    "pine": CutMaterial("pine", None, None, 2730 / 30, SHAPEOKO_K, 0.4),
    "mdf": CutMaterial("mdf", None, None, 2730 / 30, SHAPEOKO_K, 0.4),
    "pmma": CutMaterial("pmma", None, None, 2730 / 10, PLASTICS_ASSUMED, 0.4),
    "polycarbonate": CutMaterial("polycarbonate", None, None, 2730 / 10, PLASTICS_ASSUMED, 0.4),
    "hdpe": CutMaterial("hdpe", None, None, 150.0, PLASTICS_ASSUMED, 0.4),
}


@dataclass(frozen=True)
class Cut:
    """A cut's mean forces (R1): `ft` the mean tangential force, `feed`, `across` and `axial` its slot averages;
    `kc` the coefficient used (N/mm²), `hm` the mean chip thickness (mm, Kienzle's) or None; `cap` the spindle's
    power at the cutter over the cutting speed (F̄t at most that), or None; `text` the working, sources and spread."""

    ft: Quantity
    feed: Quantity
    across: Quantity
    axial: Quantity
    kc: float
    hm: float | None
    cap: Quantity | None
    text: str

    def __str__(self) -> str:
        return self.text


def cutting_force(material, cutter, *, fz, ap, ae, spindle=None, rpm=None, kc=None) -> Cut:
    """The mean force of a cut (R1 spec §4): `material` a name in `CUT_MATERIALS` ("aluminium_6061", "hardwood",
    "mdf", "pmma", ...), `cutter` an `EndMill` (part or spec: its diameter and flutes), `fz` the feed per tooth, `ap`
    the depth and `ae` the width of cut (a slot: ae = D). `spindle` (a `Spindle` part or its spec) and `rpm` (default its top speed) give
    the power cap, F̄t ≤ P/vc (its shaft power at the cutter); `kc` a coefficient of your own (a stress) replaces the
    table's. Returns a `Cut`; no force is assumed: state the one you design to."""
    source = caller_source()
    from aicad.parts.tool_data import EndMillSpec

    spec = getattr(cutter, "spec", cutter)
    if not isinstance(spec, EndMillSpec):
        raise ModelError(f"cutting_force cutter is an EndMill (part or spec, parts.end_mill('C3D_201')), got "
                         f"{value_text(cutter)}", code="bad-check-args", source=source)
    D, z = spec.d.value, spec.flutes
    fz_, ap_, ae_ = (require(v, "length", f"cutting_force {n}", source).value for v, n in ((fz, "fz"), (ap, "ap"),
                                                                                          (ae, "ae")))
    if not (fz_ > 0 and ap_ > 0 and 0 < ae_ <= D + 1e-9):
        raise ModelError(f"cutting_force: fz and ap over 0, ae over 0 and at most the cutter's {spec.d} (a slot: "
                         f"ae={spec.d.value:g}*mm), got fz {fz}, ap {ap}, ae {ae}", code="bad-check-args",
                         source=source)
    mat = CUT_MATERIALS.get(material) if isinstance(material, str) else None
    if mat is None and kc is None:
        raise ModelError(f"cutting_force material {value_text(material)}: aicad has {', '.join(CUT_MATERIALS)}; for "
                         f"another give its coefficient, kc=300*N/mm**2 (unit power: 2730/K, K its in³/min per hp)",
                         code="bad-check-args", source=source)
    phi = math.acos(1 - 2 * ae_ / D)
    hm = 2 * fz_ * ae_ / (D * phi)
    if kc is not None:
        k, how, band = require(kc, "stress", "cutting_force kc", source).value, "your kc", None
    elif mat.kc11 is not None:
        k = mat.kc11 * hm ** -mat.mc
        how, band = (f"Kienzle kc1.1 {mat.kc11:g}N/mm² x hm^-{mat.mc:g} at hm {hm:.3g}mm ({mat.source.title})",
                     mat.band)
    else:
        k, how, band = mat.kc, f"{mat.kc:.0f}N/mm² by unit power ({mat.source.title})", mat.band
    ft = k * ap_ * ae_ * fz_ * z / (math.pi * D)
    feed, across, axial = math.pi / 4 * RADIAL.value * ft, math.pi / 4 * ft, AXIAL.value * ft
    cap = None
    text = (f"F̄t {ft:.3g}N (kc·ap·ae·fz·z/(π·D), {SANDVIK.title}): kc {k:.0f}N/mm², {how}; ap {ap_:g} x ae {ae_:g}mm, "
            f"fz {fz_:g}mm, {z} flutes on Ø{D:g}; slot means: along the feed {feed:.2g}N, across {across:.2g}N, "
            f"axial {axial:.2g}N ({SLOT_AVERAGE.title})")
    if band is not None:
        text += f"; spread ±{band:.0%} ({mat.source.note or mat.source.where})"
    if spindle is not None:
        head = getattr(spindle, "spec", spindle)
        n = (require(rpm, "angular speed", "cutting_force rpm", source).to(RPM) if rpm is not None else
             head.rpm_max.to(RPM))
        vc = math.pi * D / 1000 * n / 60  # m/s
        cap_n = head.power_out.value / vc
        cap = Quantity(cap_n, "force")
        text += (f"; {head.name}'s {head.power_out} at the cutter caps F̄t at {cap_n:.3g}N at {n:.0f}rpm (P/vc)" +
                 (": this cut asks more, the spindle stalls: a lighter cut" if ft > cap_n else ""))
    text += f"; design points 10, 25 to 30 and 50N ({DESIGN_POINTS.title}): state the force you design to"
    return Cut(Quantity(ft, "force"), Quantity(feed, "force"), Quantity(across, "force"), Quantity(axial, "force"),
               k, hm if kc is None and mat.kc11 is not None else None, cap, text)
```

  `src/aicad/parts/__init__.py`: after `from aicad.parts.tools import EndMill, Spindle` add `from aicad.parts.cutting import cutting_force`; `__all__` gains `"cutting_force"`.

- [ ] **Step 4: Run the tests.**

Run: `uv run pytest tests/parts/test_r1_cutting.py tests/test_meta.py tests/test_errors.py tests/test_message_values.py -q`
Expected: PASS.

- [ ] **Step 5: Commit.**

```bash
git add src/aicad/parts/cutting.py src/aicad/parts/__init__.py tests/parts/test_r1_cutting.py
git commit -m "R1 Task 7: cutting_force, the mean force of a cut with its coefficient's source and spread

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 8: BallScrewPair and the drives rules: speed, thrust, holding (model: opus)

**Files:**
- Modify: `src/aicad/kits/mech/slide.py` (`_ends`, `support_kind`; `LeadScrewPair(..., supports=, coupler=)`, `.kind`, `.screw_part`; `BallScrewPair`), `src/aicad/kits/mech/__init__.py` (`BallScrewPair`).
- Modify: `src/aicad/kits/mech/sizing.py` (`SCREW_RULES`; `Drives.force`, `.counter`, `.rule`, `.label`, `.expanded()`; `drives(..., force=, counter=)`).
- Modify: `src/aicad/kernel/sizing.py` (rail friction; the ball screw in `_drive`; `measure_drives` split into `_Axis`, `_axis`, `_external`, `_torque_rule`; `_screw_inertia`, `_span`, `_tip_port`, `_speed_rule`, `_kind`, `_nut_reach`, `_thrust_rule`, `_holding_rule`), `src/aicad/kernel/measure.py` (`_run_part_checks` expands declarations), `src/aicad/kernel/structure.py` (a load case reads one `Drives` result per drive).
- Modify: `src/aicad/parts/drive_data.py` (`MU_RAIL` HIWIN's 0.004, `RAIL_SEAL_SOURCE`, `RAIL_SEAL`), `src/aicad/diagnostics.py` (`backdrives`, `stall-thrust`).
- Modify: `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2 (the two warning codes; `tests/test_meta.py` reads it).
- Create: `tests/mech/test_r1_drives.py`.
- Run also: `tests/mech/test_sizing.py`, `tests/mech/test_a1_sizing.py`, `tests/mech/test_r1_supply.py`, `tests/mech/test_lead_screw.py`, `tests/mech/test_train.py`, `tests/mech/test_slide.py`, `tests/structure/test_holds.py`, `tests/structure/test_belt_frame.py`, `tests/test_meta.py`, `tests/kernel/test_m2d_lints.py` (with its pin, below), `tests/test_m2c_examples.py` (examples/stage's lead-screw drive now gives four passing results).
- Edit (pin, R1: the new warnings are not lints; a pre-ratified registry edit): `tests/kernel/test_m2d_lints.py:441`.

**Interfaces:**
- *Consumes:* Task 2's screw data and parts (`efficiencies`, `critical_speed`, `dn_speed`, `buckling`, `screw_yield`, `stall_thrust`, `backdrive_torque`, `fixity`, `MU_ROLLED`, `DN_ROLLED`, `SLENDER`, `THK_SPEED`, `THK_BUCKLING`, `HIWIN_EFF`, `EndSupportSpec.style`/`.axial`, `CouplerSpec.torque`), Task 3's `CarriageSpec.rail`, Task 6's `_pullout`, `_no_curve`, `_supply_fix`, `NemaSpec.brake`; E1's `kernel.loads.user_force`.
- *Produces:* `mech.BallScrewPair`; `Drives.expanded()` (four declarations for a screw drive: `rule` "", "speed", "thrust", "holding"); each rule's result, labelled `drives(motor): <rule>`; the warnings `backdrives` and `stall-thrust`. Task 11's router reads them; Task 12's help teaches them.

Decisions 22 to 28 hold the why; Measured 1 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_r1_drives.py`:

```python
"""A ball-screw drive's checks (R1 spec §3, §7): mech.BallScrewPair in drives, which gives four results (the torque,
with the accuracy reported; speed: critical speed and DN; thrust: buckling and the stall thrust into the fixed
support and through the coupler; holding: back-driving), with the supply, an external force and a counterbalance.
The axis: an SFU1204 on a BK10 and a BF10, its nut under a 6061 table on four MGN12H, a NEMA 23 through a slit
coupler."""
import pytest

from aicad import Assembly, Box, Length, Load, N, Part, Pose, build, deg, joint, kg, mm, s
from aicad.kits import mech
from aicad.parts import BallNut, BallScrew, Carriage, Coupler, EndSupport, Nema, Rail, screw_data as sd


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(500 * mm, 120 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Table(Part):
    process = "cnc"
    material = "aluminium_6061"
    t: Length = 12 * mm

    def build(self):
        self.slab = Box(150 * mm, 120 * mm, self.t)
        self.port("top", self.slab.top)


class Axis(Assembly):
    """A ball-screw axis along +x: a BK10 at +x, a BF10 at -x, the SFU1204 450mm between."""

    supply = 48
    motor_model = "23HS22-2804S"
    speed = 100 * mm / s
    force = None
    counter = None
    supports = True

    def build(self):
        self.base = Plate()
        self.bk = EndSupport("BK10").at(200 * mm, 0 * mm, 0 * mm, turn=-90 * deg)
        self.screw = BallScrew("SFU1204", 450 * mm)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut("SFU1204").at(0 * mm, 0 * mm, 22 * mm, axis="+x")
        self.table = Table().at(0 * mm, 0 * mm, 45 * mm)
        self.rails = Rail("MGN12", 450 * mm).at_each([Pose(-225 * mm, y, 0 * mm) for y in (-50 * mm, 50 * mm)])
        self.carriages = Carriage("MGN12H").at_each([Pose(x, y, 0 * mm) for x in (-40 * mm, 40 * mm)
                                                     for y in (-50 * mm, 50 * mm)])
        self.motor = Nema(23, model=self.motor_model).at(260 * mm, 0 * mm, 22 * mm, axis="-x")
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)

    def slide(self):
        return mech.Slide(self.table, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm,
                          carried=[self.nut, self.carriages], rides=[self.rails, self.screw])

    def checks(self):
        ends = dict(supports=(self.bk, self.bf), coupler=self.coupler) if self.supports else {}
        pair = mech.BallScrewPair(self.screw, self.nut, **ends)
        force = self.force() if callable(self.force) else self.force  # a Load is made here, of this axis' table
        yield mech.drives(self.motor, self.slide(), via=pair, accel=1000 * mm / s ** 2, speed=self.speed,
                          supply=self.supply, force=force, counter=self.counter)


class Up(Assembly):
    """The axis stood up: its slide along world -z (the motor lifts the table)."""

    model = "23HS22-2804S"
    counter = None

    def build(self):
        self.axis = type("A", (Axis,), {"motor_model": self.model, "counter": self.counter})().at(
            0 * mm, 0 * mm, 0 * mm, axis="+y", turn=90 * deg)


def _results(part) -> dict:
    return {c.name: c for c in build(part).checks if c.name.startswith("drives")}


@pytest.fixture(scope="module")
def flat():
    return _results(Axis())


def test_a_screw_drive_gives_four_results(flat):
    assert list(flat) == ["drives(motor)", "drives(motor): speed", "drives(motor): thrust", "drives(motor): holding"]
    assert all(c.status == "pass" for c in flat.values()), [c.message for c in flat.values()]


def test_the_torque_at_24_and_48v(flat):
    """R1 §7: the probe's Y rapid, about 110mN·m at 1500rpm, fails on 24V (75.3mN·m) and passes on 48V (169mN·m)."""
    ok = flat["drives(motor)"]
    assert ok.measured.to(N * mm) == pytest.approx(107.8, abs=0.5) and ok.expected.to(N * mm) == pytest.approx(169.4,
                                                                                                                abs=0.1)
    short = _results(type("A", (Axis,), {"supply": 24})())["drives(motor)"]
    assert short.status == "fail" and short.expected.to(N * mm) == pytest.approx(75.3, abs=0.1)
    assert "or a higher supply (45V: its pull-out holds to higher speeds)" in short.message, short.message
    names = [i.name for i in ok.inputs]
    assert "J_screw" in names and "η" in names and "μ balls" in names and "supply" in names
    assert "accuracy: up to 0.05mm of play in a rolled nut" in ok.message and "lead error per 300mm (C7)" in ok.message
    assert "the blocks' seal drag typical" in ok.message and next(i for i in ok.inputs if i.name == "μ").value == 0.004


def test_the_speed_rule(flat):
    c = flat["drives(motor): speed"]
    span = next(i for i in c.inputs if i.name == "span").value.value
    assert span == pytest.approx(414.0, abs=0.5)  # BK10's bearings to BF10's, along the slide
    assert "fixed-supported" in c.message and "the DN limit 4082rpm (TBI C16" in c.message, c.message
    crit = next(i for i in c.inputs if i.name == "critical").value.value
    assert crit == pytest.approx(sd.critical_speed(9.792, span, "fixed-supported"))
    fast = _results(type("A", (Axis,), {"speed": 300 * mm / s, "supply": 75})())["drives(motor): speed"]
    assert fast.status == "fail" and "4500rpm (300mm/s on a 4mm lead) is past the DN limit 4082rpm" in fast.message
    assert "a coarser lead (an SFU1610), or a ground screw (70,000: THK, Hiwin)" in fast.message, fast.message


def test_a_ball_screw_with_no_supports_names_them():
    c = _results(type("A", (Axis,), {"supports": False})())["drives(motor): speed"]
    assert c.status == "fail" and "supports=(self.bk, self.bf), coupler=self.coupler" in c.message, c.message


def test_the_thrust_rule_and_the_crash_case(flat):
    c = flat["drives(motor): thrust"]
    # the nut's farthest from the BK10 at the range's low end: 300mm (THK's fixed-supported 10, root 9.792)
    assert "buckling 10.2kN (fixed-supported, 300mm from axis.bk to the farthest nut position" in c.message, c.message
    assert "a stalled motor's 1.2N·m pushes 1.72kN into axis.bk, BK10 rated 3.1kN axial" in c.message and \
        c.warns is None
    big = _results(type("A", (Axis,), {"motor_model": "PKP268D28AA"})())["drives(motor): thrust"]
    assert big.status == "pass" and big.warns == "stall-thrust", big.message
    assert "a stalled motor's 2.26N·m pushes 3.24kN into a.bk, BK10 rated 3.1kN axial" in big.message
    assert "the coupler slips or breaks first" in big.message


def test_a_vertical_ball_screw_back_drives_unless_held():
    """R1 §7: η2 0.90 on a 1204: the table's 10.1N back-drives it with 5.8mN·m (no credit for the nut or detent)."""
    c = _results(Up())["drives(motor): holding"]
    assert c.status == "pass" and c.warns == "backdrives", c.message
    assert "table falls when unpowered: 5.8mN·m back-drives the screw (10.1N along it, η2 0.90" in c.message
    assert "add a brake (Nema(..., brake=), or a braked model) or a counterbalance (drives(..., counter=) at least " \
           "10.1N)" in c.message
    braked = _results(type("U", (Up,), {"model": "PKP268D28M-L"})())["drives(motor): holding"]
    assert braked.warns is None and "held when unpowered by u.axis.motor's brake: 2.26N·m" in braked.message
    assert next(i for i in braked.inputs if i.name == "brake").provenance == "typical"  # the holding torque, assumed
    countered = _results(type("U", (Up,), {"counter": 12 * N})())
    assert countered["drives(motor): holding"].warns is None
    assert "less a 12N counterbalance" in countered["drives(motor)"].message


def test_an_external_force_counts_along_the_slide():
    whole = _results(type("A", (Axis,), {"force": 50 * N})())["drives(motor)"]
    assert "and 50N of external force along it" in whole.message, whole.message
    loaded = _results(type("A", (Axis,), {"force": lambda self: Load(self.table.top, (30 * N, 40 * N, 0 * N))})())
    c = loaded["drives(motor)"]
    assert "and 30N of external force along it" in c.message, c.message
    assert next(i for i in c.inputs if i.name == "force").provenance == "declared"


def test_a_ball_screw_pair_is_a_train_link_as_a_lead_screw_is():
    class Trained(Axis):
        def checks(self):
            pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
            train = mech.Train([(pair, self.screw, self.slide())])
            yield mech.turns(self, train)
            yield mech.drives(self.motor, train, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48)

    checks = {c.name: c for c in build(Trained()).checks if not c.name.startswith("holes")}
    assert all(c.passed for c in checks.values()), [c.message for c in checks.values() if not c.passed]
    assert "screw -9000deg (table +100mm)" in checks["turns(screw, table)"].message  # 4mm a turn, the rest up
    assert checks["drives(motor)"].measured.to(N * mm) == pytest.approx(107.8, abs=0.5)
```

- [ ] **Step 2: Run them, see them fail.**

Run: `uv run pytest tests/mech/test_r1_drives.py -q`
Expected: FAIL (`module 'aicad.kits.mech' has no attribute 'BallScrewPair'`).

- [ ] **Step 3: The pair, the friction, the expansion.** Apply:

```diff
--- a/src/aicad/kits/mech/slide.py
+++ b/src/aicad/kits/mech/slide.py
@@ -137,16 +137,48 @@
         return Moved(self.label(p), tuple((m, move) for m in self.moving), (self,))  # A1: held to its export
 
 
+def _ends(supports, coupler, source) -> tuple:
+    """`(supports, coupler)` of a screw pair (R1): each support an `aicad.parts.EndSupport` (a BK or FK holds it
+    fixed, a BF or FF supported) or a `PillowBlock` (supported), at most two; the coupler a `Coupler` part, or None."""
+    from aicad.parts.ballscrews import EndSupport
+    from aicad.parts.motors import Coupler
+    from aicad.parts.rotary import PillowBlock
+
+    items = tuple(supports) if isinstance(supports, (list, tuple)) else (supports,)
+    for part in items:
+        if not isinstance(part, (EndSupport, PillowBlock)):
+            raise GearError(f"a screw pair's supports are its end supports, EndSupport(\"BK10\") and "
+                            f"EndSupport(\"BF10\") (a PillowBlock is a supported end), got {value_text(part)}",
+                            source=source)
+    if len(items) > 2:
+        raise GearError(f"a screw has two ends: supports=(fixed, floating), got {len(items)} supports", source=source)
+    if coupler is not None and not isinstance(coupler, Coupler):
+        raise GearError(f"a screw pair's coupler is its Coupler part (self.coupler), got {value_text(coupler)}",
+                        source=source)
+    return items, coupler
+
+
+def support_kind(part) -> str:
+    """"fixed" (a BK or FK unit) or "supported" (a BF or FF unit, a pillow block)."""
+    spec = getattr(part, "spec", None)
+    return getattr(spec, "style", "supported") if getattr(spec, "kind", "") == "end_support" else "supported"
+
+
 class LeadScrewPair:
-    """`mech.LeadScrewPair(screw, nut=None)` (D1 spec §4): a lead screw (`LeadScrew` part, or its spec) and its nut
-    (`FlangeNut` or its spec, for the screw's diameter) as a `Train` link: `Train([(lead, self.screw, self.nut)])`.
-    The nut travels `lead` per turn along the screw's own axis, toward −z for a right-hand screw turned
-    counterclockwise about +z (`travel`)."""
-
-    def __init__(self, screw, nut=None):
+    """`mech.LeadScrewPair(screw, nut=None, *, supports=(), coupler=None)` (D1 spec §4): a lead screw (`LeadScrew`
+    part, or its spec) and its nut (`FlangeNut` or its spec, for the screw's diameter) as a `Train` link:
+    `Train([(lead, self.screw, self.nut)])`. The nut travels `lead` per turn along the screw's own axis, toward −z
+    for a right-hand screw turned counterclockwise about +z (`travel`). R1: `supports` (its end supports: a pillow
+    block is a supported end) and `coupler` let `drives` check its critical speed, buckling and the thrust a stalled
+    motor pushes into them."""
+
+    kind = "lead"
+
+    def __init__(self, screw, nut=None, *, supports=(), coupler=None):
         from aicad.parts.data import FlangeNutSpec, LeadScrewSpec
 
         source = caller_source()
+        self.supports, self.coupler = _ends(supports, coupler, source)
         spec = screw.spec if isinstance(screw, Part) and isinstance(getattr(screw, "spec", None), LeadScrewSpec) \
             else screw
         if not isinstance(spec, LeadScrewSpec):
@@ -161,6 +193,7 @@
                 raise GearError(f"LeadScrewPair: the {nut_spec.name} nut is for a {nut_spec.thread_d.value:g}mm "
                                 f"screw, the screw is {spec.name}: a nut for its diameter", source=source)
         self.screw, self.nut, self.hand = spec, nut_spec, spec.thread.hand
+        self._screw_part = screw if isinstance(screw, Part) else None
 
     def __repr__(self) -> str:
         return f"LeadScrewPair({self.screw.name})"
@@ -168,6 +201,11 @@
     @property
     def lead(self) -> Quantity:
         return self.screw.lead
+
+    @property
+    def screw_part(self):
+        """The screw's part, when one was given (R1: what `drives` reads its length, mass and place from)."""
+        return getattr(self, "_screw_part", None)
 
     def travel(self, angle) -> Quantity:
         """How far the nut moves (along the screw's +z) as the screw turns `angle`."""
@@ -175,3 +213,37 @@
         h = 1.0 if self.hand == "right" else -1.0
         return Quantity(round(-h * self.lead.value * a / 360.0, 12) + 0.0, "length")
 
+
+class BallScrewPair(LeadScrewPair):
+    """`mech.BallScrewPair(screw, nut=None, *, supports=(), coupler=None)` (R1 spec §3): a ball screw
+    (`aicad.parts.BallScrew` or its spec) and its nut (`BallNut` or its spec, for its size), a `LeadScrewPair` in
+    every way the kits read one (a `Train` link, `turns`, a `Slide`'s drive), with a ball screw's efficiency (Hiwin:
+    about 0.9 both ways) in `drives`, and its `supports` (`EndSupport("BK10")` fixed, `EndSupport("BF10")`
+    supported) and `coupler` for its speed, buckling and stall checks: `drives` refuses a ball screw with none."""
+
+    kind = "ball"
+
+    def __init__(self, screw, nut=None, *, supports=(), coupler=None):
+        from aicad.parts.screw_data import BallNutSpec, BallScrewSpec
+
+        source = caller_source()
+        self.supports, self.coupler = _ends(supports, coupler, source)
+        spec = screw.spec if isinstance(screw, Part) and isinstance(getattr(screw, "spec", None), BallScrewSpec) \
+            else screw
+        if not isinstance(spec, BallScrewSpec):
+            raise GearError(f"BallScrewPair screw is a BallScrew part or a ball screw spec (parts.ball_screw("
+                            f"\"SFU1204\")), got {value_text(screw)}", source=source)
+        nut_spec = nut.spec if isinstance(nut, Part) and isinstance(getattr(nut, "spec", None), BallNutSpec) else nut
+        if nut_spec is not None:
+            if not isinstance(nut_spec, BallNutSpec):
+                raise GearError(f"BallScrewPair nut is a BallNut part or its spec, got {value_text(nut)}",
+                                source=source)
+            if abs(nut_spec.screw_d.value - spec.d.value) > 1e-9:
+                raise GearError(f"BallScrewPair: the {nut_spec.name} nut is for a {nut_spec.screw_d.value:g}mm "
+                                f"screw, the screw is {spec.name}: BallNut(\"{spec.nut}\")", source=source)
+        self.screw, self.nut, self.hand = spec, nut_spec, "right"
+        self._screw_part = screw if isinstance(screw, Part) else None
+
+    def __repr__(self) -> str:
+        return f"BallScrewPair({self.screw.name})"
+

--- a/src/aicad/kernel/measure.py
+++ b/src/aicad/kernel/measure.py
@@ -187,6 +188,8 @@
             declared.append(decl)
     except (Exception, SystemExit) as err:  # sys.exit() in checks(): for `on_error` to judge
         error = _handled(on_error, err, part.path)
+    # R1: a declaration that gives several results (a screw drive's speed, thrust and holding) stands for them
+    declared = [x for d in declared for x in (d.expanded() if hasattr(d, "expanded") else (d,))]
     from aicad.hole.checks import auto_checks  # M6a: a spec-made Holes brings its own checks
 
     declared += auto_checks(part)

--- a/src/aicad/kernel/structure.py
+++ b/src/aicad/kernel/structure.py
@@ -131,7 +131,7 @@
     on = set(path)
     chosen = decl.loads
     belts = [c.part for c in node.children.values() if isinstance(c.part, Belt)]
-    drives = [x for x in declared if isinstance(x, Drives)]
+    drives = [x for x in declared if isinstance(x, Drives) and not x.rule]  # R1: a screw drive's torque, once
     loads = [x for x in (chosen or ()) if isinstance(x, Load)]
     if chosen is None:
         want_belts, want_weight, want_drives = belts, True, drives

--- a/src/aicad/parts/drive_data.py
+++ b/src/aicad/parts/drive_data.py
@@ -809,7 +983,17 @@
 INERTIA_OPEN, INERTIA_CLOSED = Factor(10.0, ORIENTAL), Factor(30.0, ORIENTAL)
 INERTIA_CLOSE = Factor(0.9, CLOSE)  # warn over 90% of the limit
 MU_BALL_BUSHING = Factor(0.003, THK_FRICTION)  # 0.001 to 0.003: the conservative end
-MU_RAIL = Factor(0.003, THK_FRICTION)  # ball LM guides 0.002 to 0.003
+MU_RAIL = Factor(0.004, Source("HIWIN linear guideways (2024)", "§2.6.1: F = μ·W + S; 'In general, the friction "
+                                 "coefficient is about 0.004, depending on the series'", "maker",
+                                 url="https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf",
+                                 note="R1: THK gives 0.002 to 0.003; HIWIN's is the conservative one"))
+RAIL_SEAL_SOURCE = Source("a miniature guide block's seal resistance", "size 9 0.2N, 12 0.59N, 15 1.18N per block (BSQ "
+                          "AM series, the unit inferred); HG 2.0N (THK HSR15 UU, a reseller snippet)", "typical",
+                          url="https://pibsales.com/wp-content/uploads/2024/03/BBSQ_Minature-Guide-1.pdf",
+                          note="assumed: no HIWIN figure; below 10% of C the seals and grease make most of the drag")
+RAIL_SEAL = {"MGN9": sourced(0.2 * N, RAIL_SEAL_SOURCE), "MGN12": sourced(0.6 * N, RAIL_SEAL_SOURCE),
+             "MGN15": sourced(1.2 * N, RAIL_SEAL_SOURCE), "HGR15": sourced(2.0 * N, RAIL_SEAL_SOURCE),
+             "HGR20": sourced(2.0 * N, RAIL_SEAL_SOURCE)}
 MU_PRINTED = Factor(0.25, PBC)
 SEAL_DRAG = sourced(0.3 * N, THK_SEAL)  # per sealed linear bushing
 LM8UU_DYNAMIC = sourced(265 * N, THK_388)

--- a/src/aicad/kernel/sizing.py
+++ b/src/aicad/kernel/sizing.py
@@ -57,12 +57,17 @@
     weight = m_kg * G_MM / 1000 * normal
     if balls or rails:
         mu = dd.MU_BALL_BUSHING if balls else dd.MU_RAIL
-        seals = len(balls) * dd.SEAL_DRAG.value
-        inputs = [Input("μ", mu.value, "datasheet", str(mu.source))]
         if balls:
-            inputs.append(Input("seal drag", f"{len(balls)} x {dd.SEAL_DRAG}", "typical", str(dd.SEAL_DRAG.source)))
-        caveat = "; seal drag extrapolated from THK LMF13's 0.294N" if balls else ""
-        return mu.value * weight + seals, inputs, caveat
+            seals = len(balls) * dd.SEAL_DRAG.value
+            inputs = [Input("μ", mu.value, "datasheet", str(mu.source)),
+                      Input("seal drag", f"{len(balls)} x {dd.SEAL_DRAG}", "typical", str(dd.SEAL_DRAG.source))]
+            return mu.value * weight + seals, inputs, "; seal drag extrapolated from THK LMF13's 0.294N"
+        # R1: HIWIN's μ and each block's seal drag (typical, by its rail's size)
+        drags = [dd.RAIL_SEAL.get(c.spec.rail, dd.RAIL_SEAL["MGN12"]) for c in rails]
+        seals = sum(d.value for d in drags)
+        inputs = [Input("μ", mu.value, "datasheet", str(mu.source)),
+                  Input("seal drag", f"{len(rails)} blocks, {_n(seals)}", "typical", str(dd.RAIL_SEAL_SOURCE))]
+        return mu.value * weight + seals, inputs, "; the blocks' seal drag typical (a generic miniature guide's)"
     return dd.MU_PRINTED.value * weight, [Input("μ", dd.MU_PRINTED.value, "typical", str(dd.MU_PRINTED.source))], \
         "; no bearing among its parts: a printed bushing's μ 0.25 (a placeholder)"
 
@@ -94,7 +99,19 @@
         return _Drive(r, f"{decl.pulley.spec.teeth}T pulley", inputs, dd.ETA.value,
                       "a smaller pulley (then check its teeth in mesh)", "a larger pulley",
                       "a longer motor, a smaller pulley or less acceleration")
+    from aicad.kits.mech.slide import BallScrewPair
+    from aicad.parts import screw_data as sd
+
     screw = decl.link.screw
+    if isinstance(decl.link, BallScrewPair):  # R1: Hiwin's efficiency at the balls' circle, TBI's rolled μ
+        eta, _, theta = sd.efficiencies(screw.lead.value, screw.pitch_d.value)
+        inputs = (Input("lead", screw.lead, "datasheet", screw.name),
+                  Input("η", eta, "derived", f"η1 = tanθ/tan(θ+β): θ {theta:.3g}deg at Dm {screw.pitch_d} "
+                                             f"({sd.HIWIN_EFF})"),
+                  Input("μ balls", sd.MU_ROLLED.value, "datasheet", str(sd.MU_ROLLED.source)))
+        return _Drive(screw.lead.value / (2 * math.pi), f"{screw.name} ball screw", inputs, eta,
+                      "a finer lead (more torque, less speed)", "a coarser lead (an SFU1610)",
+                      "a longer motor, a finer lead or less acceleration")
     thread = screw.thread
     d2 = thread.pitch_d.value
     eta, lam = dd.screw_efficiency(decl.link.lead.value, d2, thread.flank_angle.value, dd.MU_NUT.value)
```

  `src/aicad/kits/mech/__init__.py`: `from aicad.kits.mech.slide import BallScrewPair, LeadScrewPair, Slide`; `"BallScrewPair"` in `__all__`.

- [ ] **Step 4: The declaration.** `src/aicad/kits/mech/sizing.py`: `import dataclasses` at the head; after `torque_text`, `SCREW_RULES = ("speed", "thrust", "holding")`; replace `Drives` and `drives` (as Task 6 left them) with:

```python
@dataclass(frozen=True, eq=False)
class Drives(Declaration):
    """`drives(...)`'s declaration (G2b spec §3): `motor` (a `Nema` child), the `slide` it moves and the `link` that
    moves it (a `Belt` and its `pulley`, or a `LeadScrewPair`), `accel`, `speed`, `safety`, `closed_loop`, `friction`
    (a force, or None: by the slide's bearings); `load` the motion as given (the `Train` or the `Slide`: A1, the one
    a sub-assembly must export). R1: `supply` (volts, or None), `force` (an external force on the slide: a force, or a
    `Load` whose component along the slide counts), `counter` (a counterbalance's lift, or None), and `rule`: "" the
    torque (and, on a screw, its accuracy), else one of a screw drive's `SCREW_RULES`, each its own result
    (`expanded`)."""

    motor: object = None
    slide: object = None
    link: object = None
    pulley: object = None
    accel: Quantity | None = None
    speed: Quantity | None = None
    safety: float | None = None
    closed_loop: bool = False
    friction: Quantity | None = None
    load: object = None
    supply: float | None = None
    force: object = None
    counter: Quantity | None = None
    rule: str = ""

    def default_name(self) -> str:
        from aicad.checks import short_name

        return f"drives({short_name(self.motor)})"

    @property
    def label(self) -> str:
        base = self.name if self.name is not None else self.default_name()
        return f"{base}: {self.rule}" if self.rule else base

    def expanded(self) -> tuple:
        """The results it gives (R1): a screw drive (a lead or ball screw) its torque and its speed, thrust and holding
        rules, each a declaration of its own; a belt drive its torque alone."""
        from aicad.kits.mech.slide import LeadScrewPair

        if self.rule or not isinstance(self.link, LeadScrewPair):
            return (self,)
        return (self, *(dataclasses.replace(self, rule=r) for r in SCREW_RULES))


def drives(motor, load, *, accel, speed, safety=None, via=None, closed_loop=False, friction=None, supply=None,
           force=None, counter=None, name: str | None = None) -> Drives:
    """`motor` (a `Nema` child) drives `load` at `accel` and `speed` (G2b spec §3, Oriental Motor's chain): `load` a
    `Train` whose first link is a belt or lead-screw link driving a `Slide`, or a `Slide` with `via=` its `Belt` or
    `LeadScrewPair`. The required torque (T_L + T_a) x `safety` (default 2, Oriental's for an open-loop stepper)
    against the pull-out torque at the speed's rpm (MOONS' fractions), the inertia ratio against 10 (30 with
    `closed_loop`), the belt's pull against Gates' rated working tension x its teeth-in-mesh factor; `friction` a
    force replaces the bearings' (LM8UU: THK's 0.003 and 0.3N of seal drag each, extrapolated). On a slide off level
    the weight along it is added (gravity the built root's -z, named in the check's line and inputs): `friction` is
    the guides' drag alone, never the weight (router probe: a Z axis given both counted it twice).

    R1: `supply` the motor driver's supply in volts, a plain number (`supply=48`): the pull-out curve of the highest
    supply the motor has a curve for at or under it (a NEMA 23 needs one; a NEMA 17's MOONS curves are 24V). `force` an
    external force on the slide: a force (all of it along the slide, the conservative reading) or a
    `structure.Load` (its component along the slide: a stated cutting force at a cutter's tip, `aicad help cutting`).
    On a lead or ball screw (`mech.BallScrewPair`, its `supports` and `coupler`) it gives three more results: speed
    (critical speed with the supports' end fixity, THK; the DN limit of a rolled ball screw, TBI), thrust (buckling
    under the peak thrust, THK; the thrust a stalled motor pushes into the fixed support and its torque through the
    coupler, a warning `stall-thrust`) and holding (an axis off level that falls when unpowered warns `backdrives`,
    unless a brake (`Nema(..., brake=)`), a counterbalance `counter` (its lift along the slide) or a self-locking lead
    screw holds it); its accuracy (play, lead error) is reported."""
    from aicad.kits.mech.belt import Belt
    from aicad.kits.mech.slide import LeadScrewPair, Slide
    from aicad.kits.mech.train import Train
    from aicad.parts.motors import Nema

    source = caller_source()
    from aicad.core.part import export_target

    motor, load, via = export_target(motor), export_target(load), export_target(via)  # A1: through exports
    if not isinstance(motor, Nema):
        raise _bad(f"drives motor is a Nema child part (self.y_motor), got {value_text(motor)}", source)
    check_part(motor, "drives motor", source)
    if isinstance(load, Train):
        link = load.links[0]  # the motor's own link: a gear stage before it would scale torque, rpm and inertia
        if not isinstance(link.pair, (Belt, LeadScrewPair)):
            later = next((k for k in load.links if isinstance(k.pair, (Belt, LeadScrewPair))), None)
            raise _bad("drives takes a Train whose first link, on the motor, is a belt's or a lead screw's driving a "
                       "Slide: mech.Train([(self.belt, self.pulley, slide)]); a gear stage before it would change the "
                       "torque, rpm and inertia, which drives does not size" + (
                           ": size the last stage alone, drives(motor, slide, via="
                           + (f"self.{short_name(later.pair)}" if isinstance(later.pair, Belt) else
                              "mech.LeadScrewPair(...)") + "), and the gears with their own checks"
                           if later is not None else ""), source)
        slide = load.slide(link.b)
        if slide is None:
            raise _bad("drives takes a Train whose first link (a belt's or a lead screw's) drives a Slide: "
                       "mech.Train([(self.belt, self.pulley, slide)])", source)
        pair, pulley = link.pair, link.a
    elif isinstance(load, Slide):
        if not isinstance(via, (Belt, LeadScrewPair)):
            raise _bad("drives of a Slide names what moves it: via=self.belt (its first loaded pulley drives it) or "
                       "via=mech.LeadScrewPair(...)", source)
        slide, pair = load, via
        pulley = next((w.part for w in via.wraps if w.spec.loaded), None) if isinstance(via, Belt) else None
        if isinstance(via, Belt) and pulley is None:
            raise _bad(f"drives via {via.path if via.owner is not None else 'a belt'}: the belt has no pulley among "
                       f"its wraps, only idlers: the motor drives it by a Pulley(...) in its wrap list", source)
    else:
        raise _bad(f"drives load is a mech.Train (a belt or lead-screw link driving a Slide) or a mech.Slide with "
                   f"via=, got {value_text(load)}", source)
    accel = require(accel, "acceleration", "drives accel", source)
    speed = require(speed, "speed", "drives speed", source)
    if safety is not None and (isinstance(safety, bool) or not isinstance(safety, (int, float)) or safety < 1):
        raise _bad(f"drives safety is a factor of 1 or more (Oriental: 1.5 to 2), got {value_text(safety)}", source)
    if friction is not None:
        friction = require(friction, "force", "drives friction", source)
    if supply is not None and (isinstance(supply, bool) or not isinstance(supply, (int, float)) or not supply > 0):
        raise _bad(f"drives supply is the driver's supply in volts, a plain number like 48 (supply=48), got "
                   f"{value_text(supply)}", source)
    if force is not None:
        from aicad.structure.holds import Load

        if not isinstance(force, Load):
            force = require(force, "force", "drives force", source)
    if counter is not None:
        counter = require(counter, "force", "drives counter", source)
        if counter.value < 0:
            raise _bad(f"drives counter is the counterbalance's lift along the slide, 0N or more, got {counter}",
                       source)
    return Drives(motor, slide, pair, pulley, accel, speed, None if safety is None else float(safety),
                  bool(closed_loop), friction, load, None if supply is None else float(supply), force, counter,
                  name=name, source=source)
```

  (Task 6's `supply` lines are in it as they were.) `kernel.structure._cases` reads one result per drive: its `drives = [x for x in declared if isinstance(x, Drives) and not x.rule]` (in the diff above).

- [ ] **Step 5: The rules.** `src/aicad/kernel/sizing.py`: replace `measure_drives` (as Task 6 left it) with these, keeping Task 6's `_no_curve` and `_supply_fix` after them:

```python
@dataclass
class _Axis:
    """What every drives rule reads of the axis (R1): the moved mass and its centre, the slide's world direction
    `v` and its rise `up`, its slope in words, the friction, the weight along it, the external force along it, the
    drive."""

    parts: list
    grams: float
    centre: tuple | None
    v: tuple
    up: float
    slope: str
    fric: float
    f_inputs: list
    caveat: str
    rise: float
    external: float
    x_inputs: list
    drive: _Drive


def _axis(node: Built, decl, reader) -> _Axis:
    from aicad.kits.mech.belt import Belt

    slide = decl.slide
    parts = list(slide.moving)
    if isinstance(decl.link, Belt):
        parts.append(decl.link)  # the band, counted whole: clamped to the carriage, all of it moves at its speed
    grams, centre = _moving_mass(reader, parts)
    m_kg = grams / 1000
    # gravity is the built root's -z: the axis' placement applied (A1: in the frame of the assembly holding the slide)
    v = placed_direction(frame_of(node, slide), slide.vector)
    up = v[2]
    up = 0.0 if abs(up) < 1e-9 else up  # level within rounding: no weight along it
    fric, f_inputs, caveat = _friction(decl, m_kg, parts, math.sqrt(max(1 - up * up, 0.0)))
    rise = abs(up) * m_kg * G_MM / 1000  # N: a slide that lifts carries its weight
    tilt = math.degrees(math.asin(min(abs(up), 1.0)))
    slope = "vertical" if tilt > 90 - 1e-6 else f"{tilt:.3g}deg from level"
    external, x_inputs = _external(node, decl, v)
    return _Axis(parts, grams, centre, v, up, slope, fric, f_inputs, caveat, rise, external, x_inputs, _drive(decl))


def _external(node: Built, decl, v) -> tuple[float, list]:
    """R1: the external force's component along the slide (N, its size: it may oppose either way) and its input; a
    plain force counts whole (the conservative reading)."""
    if decl.force is None:
        return 0.0, []
    if isinstance(decl.force, Quantity):
        return abs(decl.force.value), [Input("force", decl.force, "declared", "drives(..., force=): all of it along "
                                                                             "the slide")]
    from aicad.kernel.loads import user_force

    f = user_force(node, decl.force, "drives").force
    along = abs(sum(float(a) * b for a, b in zip(f, v)))
    return along, [Input("force", Quantity(along, "force"), "declared",
                         f"drives(..., force=Load({decl.force.port})): its component along the slide")]


def measure_drives(node: Built, decl, reader):
    """`drives` measured (G2b spec §3; R1 §3): by its `rule`, the torque (with a screw's accuracy), or a screw
    drive's speed, thrust or holding."""
    from aicad.kernel.measure import _result

    torque = decl.motor.spec.torque
    if torque is None:
        return _result(node, decl, FAIL, f"{decl.motor.path} ({decl.motor.spec.name} {decl.motor.spec.length}) has no "
                       f"torque data in aicad.parts (NEMA 17 at 34, 40 and 48mm; NEMA 23 by model, "
                       f"Nema(23, model=\"23HS22-2804S\")): give its datasheet's, Nema(..., torque=0.45*N*m, "
                       f"inertia=57*g*cm**2)")
    axis = _axis(node, decl, reader)
    if decl.rule == "speed":
        return _speed_rule(node, decl, axis)
    if decl.rule == "thrust":
        return _thrust_rule(node, decl, axis, torque)
    if decl.rule == "holding":
        return _holding_rule(node, decl, axis, reader)
    return _torque_rule(node, decl, axis, torque, reader)


def _torque_rule(node: Built, decl, axis: _Axis, torque, reader):
    from aicad.kernel.measure import _result
    from aicad.kits.mech.belt import Belt
    from aicad.kits.mech.slide import BallScrewPair, LeadScrewPair

    parts, grams, centre, drive = axis.parts, axis.grams, axis.centre, axis.drive
    m_kg = grams / 1000
    r, eta = drive.r, drive.eta
    a = decl.accel.value  # mm/s²
    v = decl.speed.value  # mm/s
    sf = decl.safety if decl.safety is not None else dd.SAFETY.value
    fric, rise, external = axis.fric, axis.rise, axis.external
    load = fric + max(rise - (decl.counter.value if decl.counter is not None else 0.0), 0.0) + external
    t_load = load * r / eta  # N·mm
    alpha = a / r  # rad/s²
    rotor = torque.rotor.to(g * (10 * mm) ** 2) * 100  # g·mm²
    screw_j, s_inputs = _screw_inertia(decl, reader)  # g·mm² (R1: a screw part's own)
    t_acc = m_kg * a / 1000 * r / eta + (rotor + screw_j) / 1e9 * 1e3 * alpha  # N·mm: J [kg·m²] · α → N·m → N·mm
    need = (t_load + t_acc) * sf
    speed_rpm = v / (2 * math.pi * r) * 60
    holding = torque.holding.value * 1000  # N·mm
    fraction, out_input, curve = _pullout(torque, speed_rpm, decl.supply)
    lifted = [Input("weight", Quantity(rise, "force"), "derived", f"m·g along the slide ({axis.slope}): drives adds "
                                                                  f"it")] if rise else []
    countered = [Input("counter", decl.counter, "declared", "drives(..., counter=): a counterbalance's lift")] \
        if decl.counter is not None else []
    inputs = [Input("m", grams * g, "measured", ", ".join(p.path for p in parts)),
              Input("a", decl.accel, "declared"), Input("v", decl.speed, "declared"), *drive.inputs,
              Input("S_f", sf, *(("declared",) if decl.safety is not None else ("datasheet", str(dd.SAFETY.source)))),
              *axis.f_inputs, *lifted, *countered, *axis.x_inputs, *s_inputs,
              _given("holding", torque.holding, "torque"), _given("rotor", torque.rotor, "inertia"),
              Input("speed", speed_rpm * rpm, "derived", f"v / (2π·r) on the {drive.what}"),
              *([Input("supply", decl.supply, "declared", "drives(..., supply=)")] if decl.supply is not None else []),
              *([out_input] if out_input is not None else [])]
    if fraction is None:
        return _result(node, decl, FAIL, _no_curve(torque, speed_rpm, decl, drive), inputs=inputs)
    avail = holding * fraction
    ratio = (m_kg * 1000 * r * r) / rotor
    limit = (dd.INERTIA_CLOSED if decl.closed_loop else dd.INERTIA_OPEN).value
    head = (f"{torque_text(Quantity(need / 1000, 'torque'))} needed (x{sf:g}) at {speed_rpm:.0f}rpm, "
            f"{torque_text(Quantity(avail / 1000, 'torque'))} available: {_times(avail, need, 1)}")
    unchecked = ("belt dynamics" if isinstance(decl.link, Belt) else
                 "the screw's preload drag and its supports' friction (unpublished)" if screw_j else
                 "the screw's own inertia (about 10 to 15% of the acceleration torque at NEMA 17 scale)")
    # router probe: the weight along a vertical slide is drives' own; friction= given it as well counted it twice
    forces = (f"friction {_n(fric)} and weight {_n(rise)}, the slide {axis.slope}: drives adds the weight along it "
              f"itself, so friction= is the guides' drag alone" if rise else "friction")
    if decl.counter is not None:
        forces += f", less a {_n(decl.counter.value)} counterbalance"
    if external:
        forces += f", and {_n(external)} of external force along it"
    tail = (f"; T_L = F·r/η with F {_n(load)} ({forces}) and η {eta:.2g} (the "
            f"{drive.what}), T_a = m·a·r/η + "
            f"J_rotor·α{' + J_screw·α' if screw_j else ''} (Oriental F-3 to F-5; its F-4 takes no η on the load's "
            f"inertia: dividing by it is conservative); pull-out {fraction:.2f} of holding at {speed_rpm:.0f}rpm "
            f"({curve}){axis.caveat}; unchecked: mid-band resonance and {unchecked}")
    if isinstance(decl.link, BallScrewPair):  # R1: reported, not checked
        sp = decl.link.screw
        tail += (f"; accuracy: up to {sp.play} of play in a rolled nut ({sp.play.source.title}) and ±{sp.lead_error} "
                 f"of lead error per 300mm (C7): firmware compensation removes the play, not the lead error")
    inertia = f"; inertia ratio {ratio:.1f} (limit {limit:g}, Oriental)"
    if need > avail:
        return _result(node, decl, FAIL, f"{head}: short; {drive.short}{_supply_fix(torque, decl)}{inertia}{tail}",
                       Quantity(need / 1000, "torque"), Quantity(avail / 1000, "torque"), inputs=inputs)
    warns = None
    driver = "" if decl.closed_loop else ", or a closed-loop driver (limit 30)"
    if ratio > limit:
        inertia += (f": over it (large ratios overshoot and undershoot): a longer motor (more rotor), "
                    f"{drive.less}{driver}")
        warns = "inertia-ratio"
    elif ratio > dd.INERTIA_CLOSE.value * limit:
        inertia += (f": close (within 10%: the masses are measured, the rotor's inertia is the catalogue's): a longer "
                    f"motor, {drive.less}{driver}")
        warns = "inertia-ratio"
    belt = ""
    if isinstance(decl.link, Belt):
        from aicad.kernel.belts import solve_belt

        solved = solve_belt(node, decl.link)
        i = next(k for k, w in enumerate(decl.link.wraps) if w.part is decl.pulley)
        teeth = solved.teeth(i)
        rated = decl.link.spec.rated_for(decl.pulley.spec.teeth).value * dd.teeth_factor(teeth)
        pull = m_kg * a / 1000 + load
        stall = holding / r
        belt = (f"; belt pull {_n(pull)} against Gates' rated {_n(rated)} (Table 6, x{dd.teeth_factor(teeth):g} at "
                f"{teeth} teeth): {_times(rated, pull, 0)}; a stalled motor pulls {_n(stall)} (SDP/SI's "
                f"{_n(decl.link.spec.sdp_working.value)} is a conservative note)")
        if pull > rated:
            return _result(node, decl, FAIL, f"{head}{inertia}{belt}: the belt's pull is over its rating: a wider belt "
                           f"or less acceleration{tail}", inputs=inputs)
    rack = _racking(node, decl, reader, parts, centre, m_kg * a / 1000 + load)
    return _result(node, decl, PASS, f"{head}{inertia}{belt}{rack}{tail}", Quantity(need / 1000, "torque"),
                   Quantity(avail / 1000, "torque"), warns=warns, inputs=inputs)
```

  and add, after `_supply_fix`:

```python
def _screw_inertia(decl, reader) -> tuple[float, list]:
    """R1: a screw part's own inertia about its axis (g·mm²), m·d²/8 from its measured mass and its outside, and its
    input; 0 with no screw part (a belt, a screw given as a spec)."""
    from aicad.kits.mech.slide import LeadScrewPair

    if not isinstance(decl.link, LeadScrewPair) or decl.link.screw_part is None:
        return 0.0, []
    part = decl.link.screw_part
    grams = reader(part)
    d = decl.link.screw.d.value
    j = grams * d * d / 8
    return j, [Input("J_screw", Quantity(j / 100, "inertia"), "derived", f"{part.path}: m·d²/8, its "
                                                                         f"{record_text(Quantity(grams, 'mass'))}")]


def _span(node: Built, decl, axis: _Axis):
    """R1: a screw drive's supports read: `(fixity, span, fixed support or None, root, lengths ok)`, the span between
    the two supports' bearings (or a single fixed support to the screw's far end), along the slide; None when the
    pair names no supports."""
    from aicad.kits.mech.slide import BallScrewPair, support_kind
    from aicad.parts import screw_data as sd

    pair = decl.link
    supports = pair.supports
    if not supports:
        return None
    v = axis.v
    at = {id(p): sum(a * b for a, b in zip(port_frame(node, p.axis).origin, v)) for p in supports}
    kinds = [support_kind(p) for p in supports]
    fixity = sd.fixity(tuple(kinds))
    if len(supports) == 2:
        span = abs(at[id(supports[0])] - at[id(supports[1])])
    else:
        if pair.screw_part is None:
            return fixity, None, supports[0], None
        ends = [sum(a * b for a, b in zip(port_frame(node, port).origin, v))
                for port in (pair.screw_part.ports["bottom"], pair.screw_part.ports[_tip_port(pair.screw_part)])]
        span = max(abs(e - at[id(supports[0])]) for e in ends)
    fixed = next((p for p, k in zip(supports, kinds) if k == "fixed"), None)
    root = pair.screw.root.value if isinstance(pair, BallScrewPair) else pair.screw.thread.minor_d.value
    return fixity, span, fixed, root


def _tip_port(part) -> str:
    return "motor_tip" if "motor_tip" in part.ports else "top"


def _speed_rule(node: Built, decl, axis: _Axis):
    """R1: the screw's speed against its critical speed (THK eq. 7 with the supports' end fixity, over the span
    between them) and, rolled ball screws, the DN limit (TBI C16); each fails, naming it."""
    from aicad.kernel.measure import _result
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    pair = decl.link
    lead = pair.lead.value
    n = decl.speed.value * 60 / lead
    ball = isinstance(pair, BallScrewPair)
    read = _span(node, decl, axis)
    inputs = [Input("speed", n * rpm, "derived", f"v·60/lead: {decl.speed} on a {lead:g}mm lead")]
    if read is None:
        if ball:
            return _result(node, decl, FAIL, f"{pair.screw.name}'s supports are not given, so its critical speed and "
                           f"buckling cannot be read: mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, "
                           f"self.bf), coupler=self.coupler)", inputs=inputs)
        return _result(node, decl, PASS, f"{n:.0f}rpm; its critical speed unchecked: no supports given "
                       f"(mech.LeadScrewPair(..., supports=(...)) reads it)", inputs=inputs)
    fixity, span, _, root = read
    if span is None:
        return _result(node, decl, FAIL, f"{pair.screw.name} on one support: give the screw's part, "
                       f"mech.{type(pair).__name__}(self.screw, ...), so its free end is read", inputs=inputs)
    crit = sd.critical_speed(root, span, fixity)
    inputs += [Input("root", root * mm, "datasheet", str(pair.screw.root.source) if ball else
                     f"{pair.screw.name}'s minor diameter"),
               Input("span", span * mm, "measured", "between its supports' bearings along the slide" if
                     len(pair.supports) == 2 else "from its support to its far end"),
               Input("fixity", fixity, "measured", ", ".join(f"{p.path} {_kind(p)}" for p in pair.supports)),
               Input("critical", crit * rpm, "derived", str(sd.THK_SPEED))]
    limits = [(crit, f"its critical speed {crit:.0f}rpm (THK eq. 7, x0.8 included, {fixity} over {_mm(span)})",
               "shorter supports' span, a fixed-fixed mounting, or a larger screw")]
    if ball:
        dn = sd.dn_speed(pair.screw.pitch_d.value)
        inputs.append(Input("DN", dn * rpm, "derived", f"{sd.DN_ROLLED.value:g} / Dm {pair.screw.pitch_d} "
                                                      f"({sd.DN_ROLLED.source})"))
        limits.append((dn, f"the DN limit {dn:.0f}rpm (TBI C16, rolled: Dm·n ≤ {sd.DN_ROLLED.value:,.0f})",
                       "a coarser lead (an SFU1610), or a ground screw (70,000: THK, Hiwin)"))
    slender = span / pair.screw.d.value
    note = (f"; L/d {slender:.0f}, over TBI's {sd.SLENDER.value:g}: consult the maker" if slender > sd.SLENDER.value
            else "")
    over = [(lim, words, fix) for lim, words, fix in limits if n > lim]
    if over:
        lim, words, fix = min(over)
        return _result(node, decl, FAIL, f"{n:.0f}rpm ({decl.speed} on a {lead:g}mm lead) is past {words}: slow it, "
                       f"or {fix}{note}", n * rpm, lim * rpm, inputs=inputs)
    lowest = min(lim for lim, _, _ in limits)
    return _result(node, decl, PASS, f"{n:.0f}rpm: " + ", ".join(w for _, w, _ in limits) +
                   f": {_times(lowest, n, 1)}{note}", n * rpm, lowest * rpm, inputs=inputs)


def _kind(part) -> str:
    from aicad.kits.mech.slide import support_kind

    return support_kind(part)


def _nut_reach(node: Built, decl, axis: _Axis, from_at: float) -> float:
    """The farthest the nut gets from `from_at` (a support's place along the slide) over the slide's range: the
    moving part carrying the pair's nut (else the slide's part), at both ends of the range."""
    from aicad.kernel.measure import _unit_of

    slide = decl.slide
    spec = decl.link.nut
    nut = next((p for p in slide.moving if spec is not None and getattr(p, "spec", None) is spec), slide.part)
    here = sum(a * c for a, c in zip(_unit_of(node, nut, decl).to_world((0.0, 0.0, 0.0)), axis.v))
    return max(abs(here + (p - slide.at) - from_at) for p in (slide.lo, slide.hi))


def _thrust_rule(node: Built, decl, axis: _Axis, torque):
    """R1: the peak thrust against buckling (THK eq. 5, from the fixed support to the farthest nut position) and the
    root's yield (eq. 6): over either fails; the thrust a stalled motor pushes (2π·T·η1/l) against the fixed support's
    permissible axial load, and its holding torque against the coupler's rating: over either warns `stall-thrust`."""
    from aicad.kernel.measure import _result
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    pair = decl.link
    lead = pair.lead.value
    m_kg = axis.grams / 1000
    peak = m_kg * decl.accel.value / 1000 + axis.fric + axis.rise + axis.external
    inputs = [Input("peak", Quantity(peak, "force"), "derived", "m·a + friction + weight along it + external force")]
    read = _span(node, decl, axis)
    words = []
    if read is None or read[1] is None:
        buckle_text = "buckling unchecked: no supports given"
    else:
        fixity, _, fixed, root = read
        anchor = fixed if fixed is not None else pair.supports[0]
        at = sum(a * b for a, b in zip(port_frame(node, anchor.axis).origin, axis.v))
        length = _nut_reach(node, decl, axis, at)
        p_buckle = sd.buckling(root, length, fixity) if fixity != "free" else 0.0
        p_yield = sd.screw_yield(root)
        cap = min(p_buckle, p_yield)
        inputs += [Input("buckling length", length * mm, "measured", f"{anchor.path} to the farthest nut position"),
                   Input("buckling", Quantity(p_buckle, "force"), "derived", str(sd.THK_BUCKLING)),
                   Input("yield", Quantity(p_yield, "force"), "derived", "THK eq. 6: 116·dr²")]
        buckle_text = (f"peak thrust {_n(peak)} against buckling {_n(p_buckle)} ({fixity}, {_mm(length)} from "
                       f"{anchor.path} to the farthest nut position: THK eq. 5, x0.5 included) and the root's "
                       f"yield {_n(p_yield)}: {_times(cap, peak, 0)}")
        if peak > cap:
            return _result(node, decl, FAIL, f"{buckle_text}: the screw buckles: a fixed-fixed mounting, a shorter "
                           f"stroke or a larger screw", Quantity(peak, "force"), Quantity(cap, "force"),
                           inputs=inputs)
    eta1 = sd.efficiencies(lead, pair.screw.pitch_d.value)[0] if isinstance(pair, BallScrewPair) else _drive(decl).eta
    held = torque.holding.value
    stall = sd.stall_thrust(held, lead, eta1)
    inputs.append(Input("stall thrust", Quantity(stall, "force"), "derived",
                        f"2π·T·η1/l: a stalled {decl.motor.path}'s {torque.holding} through the {lead:g}mm lead"))
    fixed = read[2] if read is not None else None
    if fixed is not None and fixed.spec.axial is not None:
        rated = fixed.spec.axial.value
        crash = (f"a stalled motor's {torque_text(torque.holding)} pushes {_n(stall)} into {fixed.path}, "
                 f"{fixed.spec.name} rated {_n(rated)} axial ({fixed.spec.axial.source.title})")
        if stall > rated:
            words.append(crash + ": a crash at stall overloads it: a smaller motor, a driver current limit, or a "
                                 "larger support unit")
        else:
            crash += f": {_times(rated, stall, 1)}"
    else:
        crash = (f"a stalled motor pushes {_n(stall)}; no fixed support with an axial rating given (a pillow block's "
                 f"is not in aicad.parts)")
    coupler = pair.coupler
    if coupler is not None and coupler.spec.torque is not None:
        c_rated = coupler.spec.torque.value
        c_text = (f"its {torque_text(torque.holding)} against {coupler.path}'s rated {torque_text(coupler.spec.torque)}"
                  f" ({coupler.spec.torque.source.title})")
        if held > c_rated:
            words.append(c_text + ": the coupler slips or breaks first: a larger coupler (Coupler(..., kind=\"slit\", "
                                  "od=25*mm): 2N·m) or a current limit")
        else:
            c_text += f": {_times(c_rated, held, 1)}"
    else:
        c_text = "the coupler's rating unchecked (coupler= not given, or it has no rating)"
    if words:
        return _result(node, decl, PASS, f"{buckle_text}; " + "; ".join(words), Quantity(stall, "force"),
                       warns="stall-thrust", inputs=inputs)
    return _result(node, decl, PASS, f"{buckle_text}; {crash}; {c_text}", Quantity(peak, "force"), inputs=inputs)


def _holding_rule(node: Built, decl, axis: _Axis, reader):
    """R1: an axis off level held when unpowered: by a self-locking lead screw (its lead angle under its friction
    angle), a counterbalance at least the weight along it (`counter=`), or a brake of at least twice the back-driving
    torque (the research's rule, no credit for the nut's drag or the motor's detent); else it warns `backdrives`."""
    from aicad.kernel.measure import _result
    from aicad.kits.mech.slide import BallScrewPair
    from aicad.parts import screw_data as sd

    from aicad.checks import short_name

    pair = decl.link
    name = short_name(decl.slide.part)
    if not axis.rise:
        return _result(node, decl, PASS, f"{name}'s slide is level: its weight does not back-drive the screw")
    counter = decl.counter.value if decl.counter is not None else 0.0
    weight = axis.rise
    inputs = [Input("weight", Quantity(weight, "force"), "derived", f"m·g along the slide ({axis.slope})")]
    if decl.counter is not None:
        inputs.append(Input("counter", decl.counter, "declared", "drives(..., counter=)"))
        if counter >= weight - 1e-9:
            return _result(node, decl, PASS, f"held when unpowered: the counterbalance's {_n(counter)} carries "
                           f"{name}'s {_n(weight)} along the slide (it rises, not falls)", inputs=inputs)
    lead = pair.lead.value
    if isinstance(pair, BallScrewPair):
        _, eta2, theta = sd.efficiencies(lead, pair.screw.pitch_d.value)
        how = f"η2 {eta2:.2f} (Hiwin M5, θ {theta:.3g}deg, μ {sd.MU_ROLLED.value:g})"
    else:
        thread = pair.screw.thread
        lam = math.atan(lead / (math.pi * thread.pitch_d.value))
        phi = math.atan(dd.MU_NUT.value / math.cos(math.radians(thread.flank_angle.value)))
        if lam <= phi:
            return _result(node, decl, PASS, f"held when unpowered: {pair.screw.name} self-locks, its lead angle "
                           f"{math.degrees(lam):.2g}deg under its friction angle {math.degrees(phi):.2g}deg (μ "
                           f"{dd.MU_NUT.value:g}, {dd.MU_NUT.source.title}; Shigley)", inputs=inputs)
        eta2 = math.tan(lam - phi) / math.tan(lam)
        how = f"η2 {eta2:.2f} (its lead angle {math.degrees(lam):.2g}deg over its friction angle)"
    net = weight - counter
    t_bd = sd.backdrive_torque(net, lead, eta2)
    inputs.append(Input("back-drive", Quantity(t_bd, "torque"), "derived", f"F·l·η2/(2π) ({sd.HIWIN_EFF.title} "
                                                                          f"M20)"))
    brake = decl.motor.spec.brake
    if brake is not None:
        inputs.append(_given("brake", brake, "brake"))
        if brake.value >= 2 * t_bd:
            return _result(node, decl, PASS, f"held when unpowered by {decl.motor.path}'s brake: "
                           f"{torque_text(brake)} against twice the {torque_text(Quantity(t_bd, 'torque'))} that "
                           f"back-drives the screw ({_n(net)} along it, {how})", Quantity(t_bd, "torque"),
                           inputs=inputs)
    short = (f"; its brake's {torque_text(brake)} is under twice that" if brake is not None else "")
    return _result(node, decl, PASS, f"{name} falls when unpowered: {torque_text(Quantity(t_bd, 'torque'))} "
                   f"back-drives the screw ({_n(net)} along it, {how}; no credit for the nut's drag or the motor's "
                   f"detent){short}; add a brake (Nema(..., brake=), or a braked model) or a counterbalance "
                   f"(drives(..., counter=) at least {_n(weight)})", Quantity(t_bd, "torque"), warns="backdrives",
                   inputs=inputs)
```

  Notes:
  - A level slide's holding rule passes at once; a lead screw with no supports passes its speed rule "unchecked" (D1's stands have none: their results stay passing).
  - `_nut_reach` finds the moving part that carries the pair's nut (by its spec), else the slide's part, and measures from the fixed support's `axis` port along the slide's world direction.
  - `_external` reads a `Load` through `kernel.loads.user_force` (E1's), its component along the slide; a bare force counts whole.

- [ ] **Step 6: The codes.** `src/aicad/diagnostics.py`, in `ALLOWABLE` after `"inertia-ratio", "servo-preload", "rod-sag",`:

```python
             # R1: a screw drive's axis that falls when unpowered; a stalled motor's thrust past its support's or
             # coupler's rating
             "backdrives", "stall-thrust",
```

  Main spec §4.2 (`docs/superpowers/specs/2026-09-26-aicad-design.md`), after the `screw-protrudes` entry:

```markdown
- `backdrives` (warning, allowable: a passing `drives` holding rule (R1)): a lead or ball screw axis off level that falls when unpowered: its load's back-driving torque at the motor, F·l·η2/(2π) (Hiwin M20; no credit for the nut's drag or the motor's detent), held by no brake of at least twice it (`Nema(..., brake=)`, or a braked model), no counterbalance of at least its weight along the slide (`drives(..., counter=)`) and no self-locking lead screw; the message names the torque and both fixes.
- `stall-thrust` (warning, allowable: a passing `drives` thrust rule (R1)): a stalled motor's holding torque, as thrust through the screw (2π·T·η1/l), over its fixed support's permissible axial load (THK), or the torque over its coupler's rating (Misumi): the crash case; a smaller motor, a driver current limit, a larger support unit or coupler.
```

- [ ] **Step 7: The pin.** `tests/kernel/test_m2d_lints.py:441`: the allowable codes that are not lints gain, after `"screw-protrudes"`, `# R1: warnings from drives' thrust and holding rules, not lints` and `"stall-thrust", "backdrives"` (Task 10 adds `"foot-load"`).

- [ ] **Step 8: Run the tests.**

Run: `uv run pytest tests/mech/test_r1_drives.py tests/mech/test_sizing.py tests/mech/test_a1_sizing.py tests/mech/test_r1_supply.py tests/mech/test_lead_screw.py tests/mech/test_train.py tests/mech/test_slide.py tests/structure/test_holds.py tests/structure/test_belt_frame.py tests/test_meta.py tests/kernel/test_m2d_lints.py tests/test_m2c_examples.py -q`
Expected: PASS.

- [ ] **Step 9: Commit.**

```bash
git add src/aicad/kits/mech/slide.py src/aicad/kits/mech/__init__.py src/aicad/kits/mech/sizing.py \
  src/aicad/kernel/sizing.py src/aicad/kernel/measure.py src/aicad/kernel/structure.py src/aicad/parts/drive_data.py \
  src/aicad/diagnostics.py docs/superpowers/specs/2026-09-26-aicad-design.md tests/mech/test_r1_drives.py \
  tests/kernel/test_m2d_lints.py
git commit -m "R1 Task 8: mech.BallScrewPair; drives' speed, thrust and holding rules on a screw drive, its force, counterbalance and supply

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 9: turns over N slides, allow=, and covers (model: opus)

**Files:**
- Modify: `src/aicad/kits/mech/checks.py` (`_slide_turns(..., allow=)`, `_allow`, `_allowed_parts`; `_Grid` over N slides; `_grid_turns(..., allow=)`, `_listed`; `_line(s, others, n)`; `turns(..., allow=)` and its refusals), `src/aicad/checks.py` (`RigidSweep.allow`).
- Modify: `src/aicad/kernel/measure.py` (`itertools`; `_allow_note`; the `Covers` dispatch; `_pair_units` and `_probe` read `_allowed`; the allow failure in `_sweep_with_bands`; `_listed_names`; `grid_lines`' `s` a float; `_grid_sweep` over N slides).
- Create: `src/aicad/kits/mech/covers.py`, `src/aicad/kernel/covers.py`; modify `src/aicad/kits/mech/__init__.py` (`covers`).
- Create: `tests/mech/test_r1_turns.py`.
- Run also: `tests/mech/test_turns.py`, `tests/mech/test_two_axes.py`, `tests/mech/test_a1_turns.py`, `tests/mech/test_slide.py`, `tests/mech/test_belt_motion.py`, `tests/mech/test_belt_ok.py`, `tests/kernel/test_rigid_sweep.py`, `tests/test_plotter_axis.py`, `tests/test_plotter.py`.

**Interfaces:**
- *Consumes:* G2b's rectangle (`_Grid`, `grid_lines`, `_grid_sweep`, `_Bands`, `_pair_units`, `_probe`), A1's exports (`motion_of`, `_children`, `_exported`, `frame_of`, `_motion_trsf`), Task 4's `EndMill.tip` port.
- *Produces:* `turns(self, [s1, s2, ..., sN], allow=[(cutter, part, depth)])`; `turns(self, slide, allow=...)`; `mech.covers(tip, area, *, by, on=None, name=None)`; `RigidSweep.allow`; `_Grid.moves(part, i) -> float` (Task 10 returns 0.5 for a chain). Task 11's router sweeps its three axes with them.

Decisions 29 to 31 hold the why; Measured 5 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_r1_turns.py`:

```python
"""Three-axis travel and the tool's reach (R1 spec §4, §7): turns over N slides (each pair along the motion it has
relative to the other, the box's lines the product of each slide's), the cutter allowed into a sacrificial part up to
a depth (allow=), covers: a tip reaching a rectangle over its slides. A mill in miniature: a table on y carrying a
spoilboard, a head on x carrying a pin (the cutter, its tip 14mm over the board) on a z slide."""
import pytest

from aicad import Assembly, Box, Cylinder, Datum, Length, Part, build, mm, xyz
from aicad.kits import mech


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"
    size: Length = 10 * mm

    def build(self):
        self.body = Box(self.size, self.size, self.size)


class Board(Part):
    process = "cnc"
    material = "mdf"

    def build(self):
        self.body = Box(120 * mm, 120 * mm, 6 * mm)
        self.port("face", self.body.top)


class Pin(Part):
    """A cutter: a 6mm pin 30 long hanging down from z = 0, its tip at z = -30."""

    process = "none"
    material = "steel"

    def build(self):
        self.body = Cylinder(3 * mm, 30 * mm).at(0 * mm, 0 * mm, -30 * mm)
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, -30 * mm), normal="-z")
        self.port("tip", self.tip_frame)


class Mill(Assembly):
    z_low = -10 * mm  # the z slide's low end: the pin's tip that far below where it is built
    reach = 40 * mm  # each of x and y moves +/- this
    allow = None

    def build(self):
        self.table = Block(size=20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.board = Board()  # its face at z 6
        self.head = Block(size=15 * mm).at(0 * mm, 0 * mm, 60 * mm)
        self.pin = Pin().at(0 * mm, 0 * mm, 50 * mm)  # its tip at z 20, 14 over the board
        self.post = Block(size=8 * mm).at(80 * mm, 0 * mm, 0 * mm)  # still, off the board's corner

    def slides(self):
        r = self.reach
        y = mech.Slide(self.table, along="+y", range=(-r, r), at=0 * mm, carried=[self.board])
        x = mech.Slide(self.head, along="+x", range=(-r, r), at=0 * mm, carried=[self.pin])
        z = mech.Slide(self.pin, along="+z", range=(self.z_low, 0 * mm), at=0 * mm)
        return x, y, z

    def checks(self):
        x, y, z = self.slides()
        allow = None if self.allow is None else [(self.pin, self.board, self.allow)]
        yield mech.turns(self, [x, y, z], allow=allow, name="three")


def _check(name="three", **attrs):
    return next(c for c in build(type("M", (Mill,), attrs)()).checks if c.name == name)


def test_three_slides_sweep_their_box():
    c = _check()
    assert c.passed, c.message
    assert "along head" in c.message and "over head and table" in c.message and "over head, table and pin" in \
        c.message, c.message


def test_the_cutter_plunging_into_the_board_is_a_collision():
    c = _check(z_low=-15 * mm)  # its tip 1mm into the board at the bottom of z
    assert not c.passed and "m.board and m.pin touch or overlap" in c.message, c.message
    assert c.message.startswith("at head at -40mm, table at -40mm, pin at -15mm")


def test_allowed_into_the_spoilboard_up_to_a_depth():
    ok = _check(z_low=-15 * mm, allow=2 * mm)
    assert ok.passed and "pin may enter board up to 2mm (allow=)" in ok.message, ok.message
    deep = _check(z_low=-15 * mm, allow=0.5 * mm)
    assert not deep.passed and "pin enters board deeper than the 0.5mm allowed (turns allow=): raise the cutter (a " \
                               "shorter stickout, Slide range=), or allow it deeper" in deep.message, deep.message


class Tower(Mill):
    """A tower on the table in the head's way: x and y meet it, z does not move either."""

    def build(self):
        super().build()
        self.tower = Block(size=10 * mm).at(30 * mm, 30 * mm, 55 * mm)

    def slides(self):
        x, y, z = super().slides()
        y = mech.Slide(self.table, along="+y", range=(-40 * mm, 40 * mm), at=0 * mm,
                       carried=[self.board, self.tower])
        return x, y, z

    def checks(self):
        x, y, z = self.slides()
        yield mech.turns(self, [x, y, z], name="three")
        yield mech.turns(self, [x, y], name="two")


def test_three_slides_find_what_the_rectangle_finds():
    """R1 §7: a pair two slides move meets where the two-slide rectangle meets it, at the same place."""
    three, two = (c for c in build(Tower()).checks if c.name in ("three", "two"))
    assert not three.passed and not two.passed
    assert "at head at 28.75mm, table at -40mm, pin at 0mm, tower.head and tower.tower" in three.message, three.message
    assert "at head at 28.75mm, table at -40mm, tower.head and tower.tower" in two.message, two.message
    assert three.location == pytest.approx(two.location)


@pytest.mark.parametrize("allow, words", [
    ([(None, None, 2 * mm)], "turns allow: expected a child Part like self.lid"),
    ("board", "turns allow: each item is (cutter, part, depth)"),
])
def test_allow_takes_cutter_part_depth(allow, words):
    class Bad(Mill):
        def checks(self):
            x, y, z = self.slides()
            yield mech.turns(self, [x, y, z], allow=allow if allow != "board" else [self.board])

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert words in c.message, c.message


def test_a_cutter_with_no_tip_is_refused():
    class Bad(Mill):
        def checks(self):
            x, y, z = self.slides()
            yield mech.turns(self, [x, y, z], allow=[(self.head, self.board, 1 * mm)])

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert "head has no tip port" in c.message, c.message


class Cover(Mill):
    def checks(self):
        x, y, z = self.slides()
        yield mech.covers(self.pin.tip, self.board.face, by=[x, y, z])
        yield mech.covers(self.pin.tip, (xyz(x=-30 * mm, y=-30 * mm, z=6 * mm), xyz(x=30 * mm, y=30 * mm, z=6 * mm)),
                          by=[x, y], on=self.board, name="corners")


def test_covers_names_the_shortfall_on_each_side():
    c, corners = (c for c in build(type("C", (Cover,), {"reach": 40 * mm})()).checks if c.name.startswith(("cov",
                                                                                                         "corn")))
    assert not c.passed and "short 20mm on -x; short 20mm on +x; short 20mm on -y; short 20mm on +y" in c.message
    assert "pin.tip does not reach all of board.face (120mm x 120mm) over head -40mm to 40mm, table -40mm to 40mm" \
        in c.message and "lengthen the slides' ranges (head, table: Slide range=), or a smaller area" in c.message
    assert corners.passed and "to spare 10mm on -x, 10mm on +x, 10mm on -y, 10mm on +y" in corners.message


def test_covers_passes_with_the_spare_and_leaves_out_a_slide_along_the_normal():
    c = next(c for c in build(type("C", (Cover,), {"reach": 70 * mm})()).checks if c.name.startswith("cov"))
    assert c.passed and "to spare 10mm on -x, 10mm on +x, 10mm on -y, 10mm on +y" in c.message, c.message
    assert "pin: no travel across the area" in c.message, c.message


@pytest.mark.parametrize("area, words", [
    ("pin.tip", "covers area is a face port (self.spoilboard.top) or two corners"),
    ("box", "span a box, not a rectangle"),
])
def test_covers_refuses_what_is_not_an_area(area, words):
    class Bad(Mill):
        def checks(self):
            x, y, z = self.slides()
            if area == "box":
                yield mech.covers(self.pin.tip, (xyz(x=-30 * mm, y=-30 * mm, z=0 * mm),
                                                 xyz(x=30 * mm, y=30 * mm, z=6 * mm)), by=[x, y])
            else:
                yield mech.covers(self.pin.tip, self.pin.tip, by=[x, y])

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert words in c.message, c.message
```

- [ ] **Step 2: Run them, see them fail.**

Run: `uv run pytest tests/mech/test_r1_turns.py -q`
Expected: FAIL (`turns() got an unexpected keyword argument 'allow'`).

- [ ] **Step 3: N slides and allow.** Apply:

```diff
--- a/src/aicad/kits/mech/checks.py
+++ b/src/aicad/kits/mech/checks.py
@@ -50,6 +50,7 @@
 fails, naming the position; a
 turning gear or pulley on the screw is checked at the samples, a contact
 found there bisected back to where it starts."""
+import dataclasses
 import math
 
 from aicad.checks import PartDistance, RigidSweep, Shift, Spin, Swept, check_part, short_name
@@ -402,7 +403,7 @@
                    f"assembly's own children", source)
 
 
-def _slide_turns(assembly, slide, steps, over, also, name, source) -> RigidSweep:
+def _slide_turns(assembly, slide, steps, over, also, name, source, allow=()) -> RigidSweep:
     """`turns(self, slide)`: its part and carried parts along `slide.vector`, from the range's low end to its high
     (or from where it is built, `over` further), against every still unit (`_units`) but its rides."""
     _children(assembly, slide.moving, "slide", source, motion=slide)
@@ -425,8 +426,38 @@
         return slide.label(round(p, 6)), tuple((m, move) for m in slide.moving)
 
     extra = _also(also, assembly, source, set(slide.moving))
-    return _stroke(assembly, slide.moving, (), at, n, abs(p1 - p0), extra, slide.rides,
-                   name if name is not None else f"turns({short_name(slide.part)})", source)
+    sweep = _stroke(assembly, slide.moving, (), at, n, abs(p1 - p0), extra, slide.rides,
+                    name if name is not None else f"turns({short_name(slide.part)})", source)
+    return dataclasses.replace(sweep, allow=allow, named=sweep.named + _allowed_parts(allow)) if allow else sweep
+
+
+def _allow(allow, assembly, source) -> tuple:
+    """`allow=[(cutter, part, depth), ...]` (R1): each a child cutter with a `tip` port (`aicad.parts.EndMill`, or
+    any part with one), a child part it may enter (a sacrificial spoilboard), and how deep, a length over 0."""
+    if allow is None:
+        return ()
+    items = list(allow) if isinstance(allow, list) else [allow]
+    out = []
+    for item in items:
+        if not (isinstance(item, tuple) and len(item) == 3):
+            raise _bad(f"turns allow: each item is (cutter, part, depth), a cutter that may enter a sacrificial part "
+                       f"so deep: allow=[(self.z.cutter, self.y.spoilboard, 2*mm)], got {value_text(item)}", source)
+        cutter, part = (check_part(x, "turns allow", source) for x in item[:2])
+        depth = require(item[2], "length", "turns allow depth", source)
+        if not depth.value > 0:
+            raise _bad(f"turns allow depth is how far the cutter may enter, over 0, got {depth}", source)
+        tip = cutter.ports.get("tip") if isinstance(cutter, Part) else None
+        if tip is None:
+            raise _bad(f"turns allow: {short_name(cutter)} has no tip port: a cutter enters along its tip's direction "
+                       f"(aicad.parts.EndMill has one; give your part self.port(\"tip\", Datum.frame(..., "
+                       f"normal=\"-z\")))", source)
+        out.append((cutter, part, depth.value))
+    return tuple(out)
+
+
+def _allowed_parts(allow) -> tuple:
+    """The parts `allow` names, once each: resolved with the export rule as any named part (A1)."""
+    return tuple(dict.fromkeys(p for c, part, _ in allow for p in (c, part)))
 
 
 def _label(lead, d: float, moves) -> str:
@@ -679,39 +710,51 @@
 
 
 class _Grid:
-    """Two slides' rectangle (G2b Task 9 fix round 1, overriding Decision 31's lines at a fixed spacing): `line(p)` is
-    `along`'s whole range with `across` at `p` (mm along it), a continuous stroke `(at, ts, span)` of `n` steps; the
-    kernel picks each pair's positions `p` from the pair's boxes (`kernel.measure._grid_sweep`). `bent`: the belts
-    that `across` bends (some of their wraps and clamps' owners move with it, not all); `rigid`: the belts it moves
-    whole (every wrap and clamp's owner moves with it), which it moves as it moves a part."""
-
-    def __init__(self, across, along, n: int, bent=(), rigid=()):
-        self.across, self.along, self.n, self.bent, self.rigid = across, along, n, tuple(bent), tuple(rigid)
-
-    def moves(self, part) -> bool:
-        """Whether `across` moves `part` (a pattern: any of its instances; a belt it moves whole: G2b final fixes, a
-        belt rigid with the first-listed slide was never swept against still parts)."""
-        if any(part is b for b in self.rigid):
-            return True
+    """Two or more slides' box (G2b Task 9 fix round 1, overriding Decision 31's lines at a fixed spacing; R1: N
+    slides): `line(ps)` is `along`'s whole range with each slide of `across` at its position in `ps` (mm along it)
+    and the slides of `others` where they are built, a continuous stroke `(at, ts, span)` of `n` steps; the kernel
+    picks each pair's positions along each `across` slide from the pair's boxes (`kernel.measure._grid_sweep`), the
+    lines their product. `bent[i]`: the belts that `across[i]` bends (some of their wraps and clamps' owners move with
+    it, not all); `rigid[i]`: the belts it moves whole (every wrap and clamp's owner moves with it), which it moves as
+    it moves a part."""
+
+    def __init__(self, across, along, n: int, bent=(), rigid=(), others=()):
+        self.across, self.along, self.n = tuple(across), along, n
+        self.bent = tuple(tuple(b) for b in bent) or tuple(() for _ in self.across)
+        self.rigid = tuple(tuple(r) for r in rigid) or tuple(() for _ in self.across)
+        self.others = tuple(others)
+
+    def moves(self, part, i: int = 0) -> float:
+        """How fast `across[i]` moves `part`, per mm of its own travel: 1 for a part it moves (a pattern: any of its
+        instances; a belt it moves whole: G2b final fixes, a belt rigid with the first-listed slide was never swept
+        against still parts), else 0."""
+        slide = self.across[i]
+        if any(part is b for b in self.rigid[i]):
+            return 1.0
         items = part.instances if isinstance(part, PartPattern) else (part,)
-        return any(i in _leaves(self.across.moving) for i in items)
-
-    def line(self, p: float):
+        return 1.0 if any(p in _leaves(slide.moving) for p in items) else 0.0
+
+    def line(self, ps):
+        ps = tuple(ps) if isinstance(ps, (tuple, list)) else (ps,)
+        slides = (*self.across, self.along, *self.others)
+
         def at(t: float):
-            return _grid_step((self.across, self.along), (p, self.along.lo + t * (self.along.hi - self.along.lo)))
+            return _grid_step(slides, (*ps, self.along.lo + t * (self.along.hi - self.along.lo),
+                                       *(o.at for o in self.others)))
 
         return at, tuple(k / self.n for k in range(self.n + 1)), self.along.hi - self.along.lo
 
 
-def _grid_turns(assembly, slides, steps, also, name, source) -> Swept:
-    """`turns(self, [slide_x, slide_y])` (G2b Decision 31, its rectangle overridden by fix round 1): each pair swept
-    along the motion it has relative to the other: one slide's line (the other where it is built), or, moved by
-    both, the second slide's whole range on lines of the first that the kernel picks for that pair from its boxes
-    (`_Grid`: spaced under the two parts' combined width across the lines, over the band where their boxes meet),
-    continuous on every line. `also` pairs join the class of their own relative motion."""
+def _grid_turns(assembly, slides, steps, also, name, source, allow=()) -> Swept:
+    """`turns(self, [slide_x, slide_y, ...])` (G2b Decision 31, its rectangle overridden by fix round 1; R1: any
+    number of slides): each pair swept along the motion it has relative to the other: one slide's line (the others
+    where they are built), or, moved by several, the last of them's whole range on lines of the others that the
+    kernel picks for that pair from its boxes (`_Grid`: along each, spaced under the two parts' combined width
+    across it, over the band where their boxes meet; the lines their product), continuous on every line. `also`
+    pairs join the class of their own relative motion. `allow` (R1): (cutter, part, depth) pairs whose cutter may
+    enter the part up to `depth`."""
     from aicad.kits.mech.belt import Belt
 
-    sx, sy = slides
     moving = tuple(dict.fromkeys(p for s in slides for p in _leaves(s.moving)))  # A1: a sub-assembly's parts
     for s in slides:
         _children(assembly, s.moving, "slide", source, motion=s)
@@ -749,23 +792,31 @@
     for rel in sorted(classes, key=sorted):
         pairs = tuple(classes[rel])
         belts_here = tuple(b for b in belts if any(b in p for p in pairs))
-        if rel == frozenset({0, 1}):
-            grid = _Grid(sx, sy, n, bent=tuple(b for b in belts if 0 in deform[b][1]),
-                         rigid=tuple(b for b in belts if 0 in deform[b][0]))
+        if len(rel) > 1:
+            ks = sorted(rel)
+            across, along = tuple(slides[k] for k in ks[:-1]), slides[ks[-1]]
+            grid = _Grid(across, along, n, bent=tuple(tuple(b for b in belts if k in deform[b][1]) for k in ks[:-1]),
+                         rigid=tuple(tuple(b for b in belts if k in deform[b][0]) for k in ks[:-1]),
+                         others=tuple(slides[k] for k in range(len(slides)) if k not in rel))
             sweeps.append(RigidSweep(steps=(), pairs=pairs, grid=grid, fix=STROKE_FIX, source=source,
-                                     belts=belts_here, name=name))
-            what.append("over the rectangle")
+                                     belts=belts_here, name=name, allow=allow))
+            what.append("over the rectangle" if len(slides) == 2 else
+                        f"over {_listed([short_name(slides[k].part) for k in ks])}")
             continue
-        s = slides[next(iter(rel))]
-        other = slides[1 - next(iter(rel))]
-        at, ts, span = _line(s, other, n)
+        k = next(iter(rel))
+        at, ts, span = _line(slides[k], tuple(o for j, o in enumerate(slides) if j != k), n)
         sweeps.append(RigidSweep(steps=tuple(at(t) for t in ts), pairs=pairs, between=at, ts=ts, stroke=span,
-                                 fix=STROKE_FIX, source=source, belts=belts_here, name=name))
-        what.append(f"along {short_name(s.part)}")
+                                 fix=STROKE_FIX, source=source, belts=belts_here, name=name, allow=allow))
+        what.append(f"along {short_name(slides[k].part)}")
     if not sweeps:
         raise _bad("turns: nothing to sweep: no two children move apart with these slides", source)
-    return Swept(sweeps=tuple(sweeps), what=tuple(what), source=source, named=_named(extra),
-                 name=name if name is not None else f"turns({short_name(sx.part)}, {short_name(sy.part)})")
+    return Swept(sweeps=tuple(sweeps), what=tuple(what), source=source, named=_named(extra) + _allowed_parts(allow),
+                 name=name if name is not None else f"turns({', '.join(short_name(s.part) for s in slides)})")
+
+
+def _listed(names) -> str:
+    """`x and y`, `x, y and z`."""
+    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
 
 
 def _moves_at(slides, positions) -> dict:
@@ -790,16 +841,16 @@
     return label, tuple(moves.values())
 
 
-def _line(s, other, n: int):
-    """One slide's whole range, the other where it is built: `(at, ts, span)`."""
+def _line(s, others, n: int):
+    """One slide's whole range, the others where they are built: `(at, ts, span)`."""
     def at(t: float):
-        return _grid_step((s, other), (s.lo + t * (s.hi - s.lo), other.at))
+        return _grid_step((s, *others), (s.lo + t * (s.hi - s.lo), *(o.at for o in others)))
 
     return at, tuple(k / n for k in range(n + 1)), s.hi - s.lo
 
 
 def turns(first, second, mesh=None, *, sun=None, planets=None, ring=None, crank=None, steps=None, over=None,
-          also=None, name: str | None = None) -> RigidSweep | Swept:
+          also=None, allow=None, name: str | None = None) -> RigidSweep | Swept:
     """The gears turn (spec §2.6, G2a §3.4), by rigid transforms of the evaluated solids, never a rebuild:
     `turns(self, gb, sun=, planets=, ring=)` a planetary (G1); `turns(a, b, mesh)` a pair (a `Mesh` of gears or
     a rack, a `WormPair`: a the worm) over one mesh period of a (a tooth; a rack's pitch; a worm's lead) at
@@ -821,8 +872,10 @@
     `carried=`. A `Slide`'s positions keep to its range.
 
     `turns(self, [slide_x, slide_y])` (G2b): each pair along the motion it has relative to the other, the inside of
-    the rectangle along lines; `turns(self, swing)` or `turns(self, [swing, follower])`: a swing over its range, each
-    follower solved at each sample, its travel reported.
+    the rectangle along lines; any number of slides (R1: `turns(self, [x, y, z])`, the box); `turns(self, swing)` or
+    `turns(self, [swing, follower])`: a swing over its range, each follower solved at each sample, its travel
+    reported. `allow=[(self.cutter, self.spoilboard, 2*mm)]` (R1, slides only): the cutter may enter that part up to
+    the depth along its `tip` port's direction (a sacrificial spoilboard); every other contact is a collision.
 
     A sub-assembly's exported motion (`self.x.travel`, a motion port: A1) is swept from here as any motion, its parts
     moved in their own assembly's axes; a list takes them too."""
@@ -832,6 +885,10 @@
     second = ([motion_of(i, "turns", source) for i in second] if isinstance(second, (list, tuple))
               else motion_of(second, "turns", source))
 
+    if allow is not None and not (isinstance(second, Slide) or (isinstance(second, (list, tuple)) and all(
+            isinstance(i, Slide) for i in second))):
+        raise _bad("turns allow= is for slides (a cutter entering a spoilboard as the axes move): "
+                   "mech.turns(self, [x, y, z], allow=[(self.cutter, self.spoilboard, 2*mm)])", source)
     for what, value in (("mesh", mesh), ("crank", crank), ("sun", sun), ("planets", planets), ("ring", ring),
                         ("over", over)):
         if value is not None and isinstance(second, Swing):
@@ -846,18 +903,18 @@
                 raise _bad(f"turns of a list takes no {what}: mech.turns(self, [slide_x, slide_y]) or "
                            f"mech.turns(self, [swing, follower])", source)
         items = list(second)
-        if len(items) == 2 and all(isinstance(i, Slide) for i in items):
-            return _grid_turns(first, items, steps, also, name, source)
+        if len(items) >= 2 and all(isinstance(i, Slide) for i in items):
+            return _grid_turns(first, items, steps, also, name, source, _allow(allow, first, source))
         if items and isinstance(items[0], Swing) and all(isinstance(i, Follower) for i in items[1:]):
             return _swing_turns(first, items[0], items[1:], steps, also, name, source)
-        raise _bad(f"turns takes a list of two Slides ([slide_x, slide_y]) or a Swing and its Followers ([swing, "
+        raise _bad(f"turns takes a list of Slides ([slide_x, slide_y, slide_z]) or a Swing and its Followers ([swing, "
                    f"pen]), got {value_text(second)}", source)
     if isinstance(second, Slide):
         for what, value in (("mesh", mesh), ("crank", crank), ("sun", sun), ("planets", planets), ("ring", ring)):
             if value is not None:
                 raise _bad(f"turns of a slide takes no {what}: mech.turns(self, slide), over= for a stroke from "
                            f"where it is built", source)
-        return _slide_turns(first, second, steps, over, also, name, source)
+        return _slide_turns(first, second, steps, over, also, name, source, _allow(allow, first, source))
     if sun is not None or planets is not None or ring is not None or isinstance(second, Planetary):
         for what, value in (("mesh", mesh), ("also", also)):
             if value is not None:

--- a/src/aicad/kernel/measure.py
+++ b/src/aicad/kernel/measure.py
@@ -51,6 +51,7 @@
 part's frame."""
 import dataclasses
 import functools
+import itertools
 import math
 import re
 from collections.abc import Callable
@@ -298,9 +301,9 @@
 
             return measure_reach(node, decl, profile)
         if isinstance(decl, RigidSweep):
-            return _rigid_sweep(node, decl)
+            return _allow_note(_rigid_sweep(node, decl), decl.allow)
         if isinstance(decl, Swept):  # G2b: two slides, each pair along its own relative motion
-            return _swept(node, decl)
+            return _allow_note(_swept(node, decl), decl.sweeps[0].allow if decl.sweeps else ())
         if type(decl).__name__ in ("Drives", "Sag", "Lifts"):  # G2b: the engineering checks
             from aicad.checks import _MASS
             from aicad.kernel.mass import MassReader
@@ -324,6 +327,15 @@
             reader = _MASS.get() or MassReader(node, profile)
             fn = {"Drives": measure_drives, "Sag": measure_sag, "Lifts": measure_lifts}[kind]
             return _reported(node, fn(home, decl, reader))
+        if type(decl).__name__ == "Covers":  # R1: a tip over an area
+            from aicad.kernel.covers import measure_covers
+
+            _child(node, decl.tip.owner, decl)
+            if isinstance(decl.area, Port):
+                _child(node, decl.area.owner, decl)
+            for slide in decl.slides:
+                _exported(node, slide, decl)
+            return measure_covers(node, decl)
         if type(decl).__name__ == "Holds":  # E1: a load path as a frame
             from aicad.checks import _MASS
             from aicad.kernel.mass import MassReader
@@ -1757,7 +1773,35 @@
         else:
             out += [_unit(units, b), moves.get(k)]
     ux, tx, uy, ty = out
+    tx, ty = _allowed(bands, x, y, tx, ty)
     return ux, uy, tx, ty
+
+
+def _allowed(bands: "_Bands", x: Built, y: Built, tx, ty):
+    """R1 (`turns(..., allow=)`): a cutter's pair with the part it may enter is measured with that part moved `depth`
+    along the cutter's tip direction (away from it), so the cutter clashes only past that depth; any other pair as
+    given. Memoised per pair on `bands` (one sweep's)."""
+    allow = getattr(bands.decl, "allow", ())
+    if not allow:
+        return tx, ty
+    memo = bands.__dict__.setdefault("_allow_memo", {})
+    key = (id(x.part), id(y.part))
+    if key not in memo:
+        memo[key] = None
+        for cutter, part, depth in allow:
+            if {id(cutter), id(part)} != {id(x.part), id(y.part)}:
+                continue
+            n = port_frame(bands.node, cutter.ports["tip"]).n
+            shift = gp_Trsf()
+            shift.SetTranslation(gp_Vec(*(depth * c for c in n)))
+            memo[key] = ("y" if y.part is part else "x", shift)
+    found = memo[key]
+    if found is None:
+        return tx, ty
+    side, shift = found
+    if side == "y":
+        return tx, (shift if ty is None else shift.Multiplied(ty))
+    return (shift if tx is None else shift.Multiplied(tx)), ty
 
 
 def _probe(node: Built, decl: RigidSweep, ux: _Unit | None, uy: _Unit | None, x: Built, y: Built, axis,
@@ -1782,6 +1826,8 @@
             vx, vy, tx, ty = _pair_units(units, bands, x, y, moves, ("t", t))
         else:
             vx, vy, tx, ty = ux, uy, moves.get(kx), moves.get(ky)
+            if bands is not None:
+                tx, ty = _allowed(bands, x, y, tx, ty)  # R1: a cutter entering its sacrificial part
         held: list = []
         value, pairs = vx.distance(vy, tx, ty, axis, held)
         value = 0.0 if value <= _EPS else value
@@ -2246,6 +2292,13 @@
                        f"than the {bad.limit * mm} a meshing pair may be (its flank gap + 0.25 x module): "
                        f"{decl.apart_fix}{said}", bad.distance * mm, expected, code=decl.apart_code,
                        location=bad.location)
+    entered = next(((c, p, depth) for c, p, depth in decl.allow
+                    if bad is not None and {bad.a, bad.b} == {c.path, p.path}), None)
+    if entered is not None:  # R1: a cutter past its allowed depth in its sacrificial part
+        c, p, depth = entered
+        return _result(node, decl, FAIL, f"at {bad.label}, {short_name(c)} enters {short_name(p)} deeper than the "
+                       f"{depth:g}mm allowed (turns allow=): raise the cutter (a shorter stickout, Slide range=), or "
+                       f"allow it deeper{said}", bad.distance * mm, expected, location=bad.location)
     if bad is not None:
         # a stroke's failure (no code) is a plain failed check, naming the position (D1)
         hint = _sweep_rides_hint(node, decl, bad) + _as_built_hint(node, decl, bad)
@@ -2300,12 +2353,18 @@
     return lo, hi
 
 
-def grid_lines(across, ia: tuple, ib: tuple, s: int, bends: bool) -> list[float]:
+def _listed_names(names) -> str:
+    """`x`, `x and y`, `x, y and z`."""
+    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
+
+
+def grid_lines(across, ia: tuple, ib: tuple, s: float, bends: bool) -> list[float]:
     """A pair's lines over two slides' rectangle (G2b Task 9 fix round 1): positions of `across` (mm along it) at
     which the kernel sweeps the other slide's whole range. `ia`, `ib` the pair's extents along `across` as built,
     `s` how `across` moves a relative to b (+1, -1; 0 neither). Where they can touch, their boxes overlap along
     `across`: a band of positions at most their combined width wide (the Minkowski difference's extent), and a region
-    where they touch spans that width. Lines at the middles of k equal parts of the band, k odd (one at its middle,
+    where they touch spans that width. `s` may be a half (R1: a drag chain's loop, at half its slide's speed): the
+    band is then twice as long. Lines at the middles of k equal parts of the band, k odd (one at its middle,
     where parts centred in their boxes meet) and enough that the lines lie under the width less `GRID_EPS` apart,
     cross every such region; a band cut short by the range adds the range's end (a region cut there reaches it). A
     belt `across` bends (`bends`) adds both ends of the range: its band is its loop less the gap between its clamps,
@@ -2331,36 +2390,41 @@
 
 
 def _grid_sweep(node: Built, decl: RigidSweep) -> CheckResult:
-    """Two slides' rectangle (G2b Task 9 fix round 1, `RigidSweep.grid`): each pair swept continuously along the
-    second slide's whole range on its own lines of the first (`grid_lines`, from the pair's boxes as built), every
-    line a stroke of its own (`_rigid_sweep`), the bands shared by all of them (`_Bands`); the first failure, else a
-    pass naming the lines and the nearest line's reading."""
+    """Two or more slides' box (G2b Task 9 fix round 1, `RigidSweep.grid`; R1: N slides): each pair swept
+    continuously along the last slide's whole range on its own lines of the others (`grid_lines` along each, from
+    the pair's boxes as built; the lines their product), every line a stroke of its own (`_rigid_sweep`), the bands
+    shared by all of them (`_Bands`); the first failure, else a pass naming the lines and the nearest line's
+    reading. The slides are taken square to each other, as the rectangle's were."""
     grid = decl.grid
-    move = _motion_trsf(node, Shift(tuple(grid.across.vector), frame=grid.across.part.owner)).TranslationPart()
-    v = (move.X(), move.Y(), move.Z())
+    vs = []
+    for slide in grid.across:
+        move = _motion_trsf(node, Shift(tuple(slide.vector), frame=slide.part.owner)).TranslationPart()
+        vs.append((move.X(), move.Y(), move.Z()))
     units: dict = {}
     shared: dict = {}
-    bent = {id(b) for b in grid.bent}
     results, lines_total, met, never = [], 0, 0, 0
     for a, b in decl.pairs:
-        s = int(grid.moves(a)) - int(grid.moves(b))
-        bends = id(a) in bent or id(b) in bent
-        lines = grid_lines(grid.across, _across(node, decl, a, units, v), _across(node, decl, b, units, v), s, bends)
-        if not lines:
+        each = []
+        for i, slide in enumerate(grid.across):
+            s = grid.moves(a, i) - grid.moves(b, i)
+            bends = any(x is a or x is b for x in grid.bent[i])
+            each.append(grid_lines(slide, _across(node, decl, a, units, vs[i]), _across(node, decl, b, units, vs[i]),
+                                   s, bends))
+        if not all(each):
             never += 1
             continue
         met += 1
-        lines_total += len(lines)
         belts = tuple(x for x in decl.belts if x is a or x is b)
-        for p in lines:
-            at, ts, span = grid.line(p)
+        for ps in itertools.product(*each):
+            lines_total += 1
+            at, ts, span = grid.line(ps)
             line = RigidSweep(steps=tuple(at(t) for t in ts), pairs=((a, b),), between=at, ts=ts, stroke=span,
-                              fix=decl.fix, source=decl.source, belts=belts, name=decl.name)
+                              fix=decl.fix, source=decl.source, belts=belts, name=decl.name, allow=decl.allow)
             result = _rigid_sweep(node, line, shared)
             if not result.passed:
                 return result
             results.append(result)
-    across, along = short_name(grid.across.part), short_name(grid.along.part)
+    across, along = _listed_names([short_name(x.part) for x in grid.across]), short_name(grid.along.part)
     message = (f"each pair on its own lines of {along}'s range across {across}: {lines_total} line"
                f"{'' if lines_total == 1 else 's'} for {met} pair{'' if met == 1 else 's'}, spaced under the pair's "
                f"combined width across {across} over the band where their boxes meet (a region where they touch "
@@ -2376,6 +2440,15 @@
     return _result(node, decl, PASS, message)
 
 
+def _allow_note(result: CheckResult, allow) -> CheckResult:
+    """A passing sweep with `allow=` (R1) says what it let through: "; z.cutter may enter y.spoilboard up to 2mm
+    (allow=)"."""
+    if not allow or not result.passed:
+        return result
+    note = "; ".join(f"{short_name(c)} may enter {short_name(p)} up to {depth:g}mm (allow=)" for c, p, depth in allow)
+    return dataclasses.replace(result, message=f"{result.message}; {note}")
+
+
 def _swept(node: Built, decl: Swept) -> CheckResult:
     """Each sweep of a `Swept` (G2b); the first failure, else one pass naming each part of the motion."""
     passes = []

--- a/src/aicad/checks.py
+++ b/src/aicad/checks.py
@@ -453,6 +453,7 @@
     # of the second slide's range, at positions of the first it picks from the pair's boxes; `steps` is then empty
     grid: object = field(default=None, compare=False)
     named: tuple = ()  # A1 final fixes: the parts the user named, resolved with the export rule before the sweep
+    allow: tuple = ()  # R1: (cutter, part, depth mm) pairs: the cutter may enter the part so deep along its tip
 
     def default_name(self) -> str:
         return "sweep"
```

  Notes:
  - Two slides read exactly as before: the class of a pair both move is `{0, 1}`, its grid `across=(x,)`, `along=y`, no others; the message keeps "over the rectangle". `grid_lines` takes `s` as a float now (a chain's 0.5 in Task 10); its band logic is unchanged.
  - `_allowed` shifts the allowed part away from the cutter (along the cutter's `tip` n, `depth` mm) for that pair alone, memoised per pair on the sweep's `_Bands`; the boxes, the steps and every other pair are untouched.

- [ ] **Step 4: covers.** `src/aicad/kits/mech/covers.py`:

```python
"""`covers(tip, area, by=[slides])` (R1 spec §4): a tip reaches every point of a rectangle (a face, or two corners)
over its slides' ranges, the shortfall named on each side. A router's working area and a plotter's sheet are both
this check. Measured by `aicad.kernel.covers`.

    yield mech.covers(self.x.cutter.tip, self.y.spoilboard.top, by=[self.x.travel, self.y.travel])
    yield mech.covers(self.pen.tip, (xyz(x=-74*mm, y=-105*mm, z=0*mm), xyz(x=74*mm, y=105*mm, z=0*mm)),
                      by=[x, y], on=self.bed)

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.checks import Declaration, check_part, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Port, export_target
from aicad.core.units import value_text
from aicad.core.xyz import PartPoint
from aicad.errors import caller_source


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


@dataclass(frozen=True, eq=False)
class Covers(Declaration):
    """`covers(...)`'s declaration: `tip` a frame port (a cutter's or a pen's tip), `area` a face port or two
    `xyz` corners in the checking assembly's axes, `slides` the motions it reaches over, `on` the part a corner
    area moves with (None: fixed)."""

    tip: object = None
    area: object = None
    slides: tuple = ()
    on: object = None

    def default_name(self) -> str:
        what = (f"{short_name(self.area.owner)}.{self.area.name}" if isinstance(self.area, Port) else
                f"{self.area[0]} to {self.area[1]}")
        return f"covers({short_name(self.tip.owner)}.{self.tip.name}, {what})"


def covers(tip, area, *, by, on=None, name: str | None = None) -> Covers:
    """The `tip` (a frame or datum port of a child: an `EndMill`'s `tip`) reaches all of `area` (a face port of a
    child, its face's extent in its plane; or two `xyz` corners of a rectangle in the checking assembly's axes, on
    one plane, moving with the part `on` when given) over the ranges of the `by` slides (`mech.Slide`s, or a
    sub-assembly's exported travel): each slide moves the tip when it moves the tip's part and the area the other way
    when it moves the area's. A failure names the shortfall on each side and the slide to lengthen. The slides are
    taken square to each other and to the area, as turns' lines are."""
    from aicad.kits.mech.checks import motion_of
    from aicad.kits.mech.slide import Slide

    source = caller_source()
    if not (isinstance(tip, Port) and tip.kind in ("frame", "datum")):
        raise _bad(f"covers tip is a child's frame port, its tip (self.cutter.tip), got {value_text(tip)}", source)
    if isinstance(area, Port):
        if area.kind != "face":
            raise _bad(f"covers area is a face port (self.spoilboard.top) or two corners (xyz(...), xyz(...)), got "
                       f"the {area.kind} port {area}", source)
    elif not (isinstance(area, (tuple, list)) and len(area) == 2 and all(isinstance(p, PartPoint) for p in area)
              and all(c is not None for p in area for c in p.coords)):
        raise _bad(f"covers area is a face port (self.spoilboard.top) or two corners with x, y and z each "
                   f"((xyz(x=-150*mm, y=-150*mm, z=0*mm), xyz(x=150*mm, y=150*mm, z=0*mm))), got "
                   f"{value_text(area)}", source)
    else:
        area = tuple(area)
    slides = tuple(motion_of(s, "covers by", source) for s in (by if isinstance(by, (list, tuple)) else [by]))
    if not slides or not all(isinstance(s, Slide) for s in slides):
        raise _bad(f"covers by is the slides the tip reaches over, [self.x.travel, self.y.travel], got "
                   f"{value_text(by)}", source)
    if on is not None:
        if isinstance(area, Port):
            raise _bad("covers on= is for a corner area: a face port moves with its own part", source)
        on = check_part(export_target(on), "covers on", source)
    return Covers(tip, area, slides, on, name=name, source=source)
```

  `src/aicad/kernel/covers.py`:

```python
"""`mech.covers` measured (R1 spec §4): the tip's reach relative to the area over the slides' ranges, in the area's
plane, against the area's extent there; the shortfall on each side named."""
import math

from aicad.checks import FAIL, PASS, Input, Shift
from aicad.core.part import Port
from aicad.core.units import Quantity, mm, record_text
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import extent_along

AXES = (("x", (1.0, 0.0, 0.0)), ("y", (0.0, 1.0, 0.0)), ("z", (0.0, 0.0, 1.0)))


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _mm(v: float) -> str:
    return record_text(Quantity(v, "length"))


def _plane_axes(node: Built, n) -> tuple:
    """Two in-plane axes for a plane of normal `n` (world), each the checking assembly's axis nearest it, named
    (`(("x", u), ("y", v))`): the sides a message names."""
    axes = [(name, _world(node, a)) for name, a in AXES]
    picked = []
    for name, a in sorted(axes, key=lambda item: abs(_dot(item[1], n))):
        d = tuple(c - _dot(a, n) * m for c, m in zip(a, n))
        size = math.sqrt(_dot(d, d))
        if size < 1e-9 or any(abs(_dot(d, p)) > 1e-6 for _, p in picked):
            continue
        picked.append((name, tuple(c / size for c in d)))
        if len(picked) == 2:
            break
    return tuple(picked)


def _world(node: Built, v) -> tuple:
    from aicad.kernel.evaluate import placed_direction

    return placed_direction(node, v)


def measure_covers(node: Built, decl):
    from aicad.kernel.measure import _motion_trsf, _result, _unit_of
    from aicad.kernel.units import rel

    tip = port_frame(node, decl.tip)
    if isinstance(decl.area, Port):
        owner = decl.area.owner
        area = port_frame(node, decl.area)
        n = tuple(area.n)
        built = _unit_of(node, owner, decl)
        faces = [key.face for key in built.faces(built.selected(decl.area.ref))]
        what = f"{rel(node, owner)}.{decl.area.name}"
        o = area.origin
    else:
        owner = decl.on
        a, b = (node.to_world(p.coords) for p in decl.area)
        d = tuple(q - p for p, q in zip(a, b))
        flat = [i for i in range(3) if abs(d[i]) < 1e-6]
        if len(flat) != 1:
            return _result(node, decl, FAIL, f"covers: the corners {decl.area[0]} and {decl.area[1]} span a box, not "
                           f"a rectangle: give them one coordinate the same (the plane's height)")
        n = AXES[flat[0]][1]
        o, faces, what = a, None, f"{decl.area[0]} to {decl.area[1]}"
    plane = _plane_axes(node, n)
    # the area's extent along each in-plane axis
    extent = []
    for _, u in plane:
        if faces is not None:
            spans = [extent_along(f, o, u) for f in faces]
            extent.append((min(lo for lo, _ in spans), max(hi for _, hi in spans)))
        else:
            ends = (0.0, _dot(tuple(q - p for p, q in zip(a, b)), u))
            extent.append((min(ends), max(ends)))
    # the tip's reach relative to the area, along each axis
    base = tuple(t - p for t, p in zip(tip.origin, o))
    reach = [[_dot(base, u)] * 2 for _, u in plane]
    tip_part = decl.tip.owner
    lines, unused = [], []
    for slide in decl.slides:
        move = _motion_trsf(node, Shift(tuple(slide.vector), frame=slide.part.owner)).TranslationPart()
        v = (move.X(), move.Y(), move.Z())
        sign = int(_carried(tip_part, slide, node.part)) - int(owner is not None and _carried(owner, slide, node.part))
        cs = [sign * _dot(v, u) for _, u in plane]
        if all(abs(c) < 1e-9 for c in cs):  # it moves neither, or only across the area's plane (a Z over a table)
            unused.append(slide)
            continue
        for k, c in enumerate(cs):
            lo, hi = (slide.lo - slide.at) * c, (slide.hi - slide.at) * c
            reach[k][0] += min(lo, hi)
            reach[k][1] += max(lo, hi)
        lines.append(slide)
    short, spare = [], []
    for (axis, _), (e0, e1), (r0, r1) in zip(plane, extent, reach):
        for side, gap in ((f"-{axis}", e0 - r0), (f"+{axis}", r1 - e1)):
            (short if gap < -1e-6 else spare).append((side, gap))
    size = " x ".join(_mm(e1 - e0) for e0, e1 in extent)
    over = ", ".join(f"{_name(s)} {_mm(s.lo)} to {_mm(s.hi)}" for s in lines)
    inputs = [Input("area", f"{what}: {size}", "measured"), Input("slides", over, "declared")]
    if short:
        fix = "; ".join(f"short {_mm(-gap)} on {side}" for side, gap in short)
        moved = ", ".join(_name(s) for s in lines)
        return _result(node, decl, FAIL, f"{rel(node, tip_part)}.{decl.tip.name} does not reach all of {what} "
                       f"({size}) over {over}: {fix}: lengthen the slides' ranges ({moved}: Slide range=), or a "
                       f"smaller area", Quantity(-min(g for _, g in short), "length"), "0mm short on every side",
                       inputs=inputs)
    tail = (f"; {', '.join(_name(s) for s in unused)}: no travel across the area (it moves along its normal, or "
            f"moves neither)" if unused else "")
    margins = ", ".join(f"{_mm(gap)} on {side}" for side, gap in spare)
    return _result(node, decl, PASS, f"{rel(node, tip_part)}.{decl.tip.name} reaches all of {what} ({size}) over "
                   f"{over}: to spare {margins}{tail}", Quantity(min(g for _, g in spare), "length"), "0mm short",
                   inputs=inputs)


def _carried(part, slide, top) -> bool:
    """Whether `slide` moves `part`: it, or an assembly holding it below `top`, is one of the slide's moving parts."""
    ids = {id(p) for p in slide.moving}
    p = part
    while p is not None and p is not top:
        if id(p) in ids:
            return True
        p = p.owner
    return False


def _name(slide) -> str:
    from aicad.checks import short_name

    return short_name(slide.part)
```

  `src/aicad/kits/mech/__init__.py`: `from aicad.kits.mech.covers import covers` after the `checks` import; `"covers"` in `__all__`.

- [ ] **Step 5: Run the tests.**

Run: `uv run pytest tests/mech/test_r1_turns.py tests/mech/test_turns.py tests/mech/test_two_axes.py tests/mech/test_a1_turns.py tests/mech/test_slide.py tests/mech/test_belt_motion.py tests/mech/test_belt_ok.py tests/kernel/test_rigid_sweep.py tests/test_plotter_axis.py tests/test_plotter.py -q`
Expected: PASS.

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/kits/mech/checks.py src/aicad/checks.py src/aicad/kernel/measure.py src/aicad/kits/mech/covers.py \
  src/aicad/kernel/covers.py src/aicad/kits/mech/__init__.py tests/mech/test_r1_turns.py
git commit -m "R1 Task 9: turns over N slides with a cutter allowed into its spoilboard; covers, a tip over an area

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 10: Drag chains on slides; rated feet and feet_ok (model: opus)

**Files:**
- Modify: `src/aicad/parts/frame_data.py` (`IGUS_08`, `GENERIC_CHAIN`, `ChainSpec`, `_igus`, `IGUS_08_CHAINS`, `CHAIN_10X15`, `CHAINS`, `drag_chain`; `ITEMS`, `__all__`), `src/aicad/parts/frame.py` (`DragChain`), `src/aicad/parts/__init__.py`.
- Modify: `src/aicad/kits/mech/slide.py` (`Slide(..., chains=)`, `Slide.half`, `_chains`; `to()` moves the chains), `src/aicad/kits/mech/checks.py` (a chain in `_slide_turns`, `_relative`, `_Grid.moves`, `_grid_turns`, `_moves_at`).
- Modify: `src/aicad/parts/drive_data.py` (the feet's sources; `FootSpec.load_min`, `.load_max`, `.window()`, its catalog line; the rated feet; `foot()` reads a maker's part number), `src/aicad/parts/boards.py` (`Foot`'s docstring: the families).
- Create: `src/aicad/structure/feet.py`, `src/aicad/kernel/feet.py`; modify `src/aicad/structure/__init__.py`, `src/aicad/__init__.py` (`feet_ok`), `src/aicad/kernel/measure.py` (the `FeetOk` dispatch), `src/aicad/diagnostics.py` (`foot-load`), main spec §4.2.
- Create: `tests/mech/test_r1_chains.py`, `tests/structure/test_r1_feet.py`.
- Edit (pins, R1: a foot's catalog line names its load window; `foot-load` is a check's warning, not a lint; the structure area lists `feet_ok`; pre-ratified registry edits): `tests/parts/test_drive_data.py:159`, `tests/kernel/test_m2d_lints.py:441`, `tests/test_e1_discovery.py:61`.
- Run also: `tests/parts/test_drive_data.py`, `tests/parts/test_drive_bodies.py`, `tests/parts/test_drive_catalog.py`, `tests/mech/test_r1_turns.py`, `tests/mech/test_turns.py`, `tests/mech/test_two_axes.py`, `tests/mech/test_slide.py`, `tests/reach/test_a1_desk.py`, `tests/kernel/test_m2d_lints.py`, `tests/test_e1_discovery.py`, `tests/test_meta.py`, `tests/test_plotter.py`.

**Interfaces:**
- *Consumes:* Task 5's `frame_data.py` and `frame.py`, Task 9's N-slide sweep (`_Grid.moves` as a float, `grid_lines`' float `s`), A1's `kernel.access._feet` (the `Foot` units below a node), `kernel.mass.mass_and_centre`, `kernel.faces.bounds`.
- *Produces:* `DragChain(name, stroke=, pitch=)` (`length`, `links`, `bend(position)`; ports `lower`, `upper`); `Slide(..., chains=[...])`, `Slide.half(position)`; `FootSpec.load_min`, `.load_max`, `.window()`; `feet_ok(machine)`; the warning `foot-load`. Task 11's router carries a chain on X and stands on rated feet.

Decisions 32 to 34 hold the why; Measured 5 and 6 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_r1_chains.py`:

```python
"""Drag chains (R1 spec §2): igus' series 08 and a generic 10x15, the length from the stroke (L = S/2 + K, whole
links), the bend's place, and its loop rolling at half the slide's travel in turns."""
import pytest

from aicad import Assembly, Box, Length, Part, build, evaluate, mm
from aicad.kernel.faces import bounds
from aicad.kits import mech
from aicad.parts import DragChain, PartError, frame_data as fd


def test_igus_series_08():
    c = fd.drag_chain("IGUS_08_20_R38")
    assert (c.inner_w, c.inner_h, c.outer_w, c.outer_h) == (20 * mm, 15 * mm, 28.2 * mm, 19.3 * mm)
    assert (c.r, c.bend_h, c.k, c.pitch) == (38 * mm, 95 * mm, 160 * mm, 20 * mm) and c.r.source is fd.IGUS_08
    assert fd.drag_chain("IGUS_08_10_R25").k == 120 * mm and fd.CHAIN_10X15.pitch is None
    with pytest.raises(PartError) as exc:
        fd.drag_chain("IGUS_08_20_R25X")
    assert "igus series 08 (IGUS_08_<inner width>_R<radius>" in exc.value.message


def test_the_length_from_the_stroke():
    """igus: L = S/2 + K with the fixed end at mid-stroke, in whole links: 600mm on R38: 300 + 160 = 460, 23 links."""
    chain = DragChain("IGUS_08_20_R38", stroke=600 * mm)
    assert chain.length == 460 * mm and chain.links == 23
    assert DragChain("IGUS_08_20_R38", stroke=300 * mm).length == 320 * mm  # 310 up to whole links
    assert chain.bend(0 * mm).value == pytest.approx((460 - 3.14159265 * 38) / 2, abs=1e-6)
    assert chain.bend(300 * mm).value - chain.bend(0 * mm).value == pytest.approx(150)  # half the travel


def test_a_generic_chains_pitch_is_a_parameter():
    with pytest.raises(PartError) as exc:
        DragChain("CHAIN_10X15_R18", stroke=300 * mm).length
    assert "its pitch is unpublished: give it, pitch=15*mm" in exc.value.message
    # K = π·R + 2·pitch (igus' rule, unpublished for it): 150 + 86.5 = 236.5, 16 links of 15
    assert DragChain("CHAIN_10X15_R18", stroke=300 * mm, pitch=15 * mm).length == 240 * mm


def test_the_loop_is_a_half_ring_of_its_outer_section():
    x0, y0, z0, x1, y1, z1 = bounds(evaluate(DragChain("IGUS_08_20_R38", stroke=600 * mm)).shape)
    assert (x0, x1) == pytest.approx((0.0, 38 + 9.65), abs=1e-6) and y1 - y0 == pytest.approx(28.2)
    assert (z0, z1) == pytest.approx((-9.65, 2 * 38 + 9.65), abs=1e-6)


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(40 * mm, 60 * mm, 10 * mm)


class Post(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 60 * mm, 120 * mm)


class Run(Assembly):
    """A carriage over a 300mm stroke, its chain's fixed end at x = 0 and its bend built at mid-stroke, a post at
    `post_x` in the bend's way: the bend reaches 148mm + half the carriage's travel at the post's lower end."""

    post_x: Length = 400 * mm

    def build(self):
        chain = DragChain("IGUS_08_20_R38", stroke=300 * mm)
        self.chain = chain.at(chain.bend(0 * mm), 0 * mm, 0 * mm)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.post = Post().at(self.post_x, 0 * mm, 60 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])

    def checks(self):
        yield mech.turns(self, self.slide)


@pytest.mark.parametrize("post_x, passed", [(400, True), (260, True), (210, False)])
def test_the_loop_rolls_at_half_the_slides_travel(post_x, passed):
    """At 260 a full-speed loop would reach the post (148 + 150 > 255); at half speed it stops at 223."""
    [c] = [c for c in build(Run(post_x=post_x * mm)).checks if c.name.startswith("turns")]
    assert c.passed is passed, c.message
    if not passed:
        assert c.message.startswith("at carriage at 124.863mm, run.chain and run.post touch or overlap"), c.message


def test_slide_chains_takes_drag_chains():
    class Bad(Run):
        def build(self):
            super().build()
            self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), chains=[self.post])

    result = build(Bad())
    assert not result.ok and any("Slide chains takes aicad.parts.DragChain children" in d.message
                                 for d in result.diagnostics), [d.message for d in result.diagnostics]
```

  `tests/structure/test_r1_feet.py`:

```python
"""Rated feet and feet_ok (R1 spec §2): Sorbothane's hemispheres, Newport's and RS PRO's mounts with their load
windows; the machine's weight shared by equal-stiffness feet under it, rigid; over a window fails, under it warns
`foot-load`, an unrated foot (a Bumpon) is refused naming rated ones, feet in a line tip."""
import pytest

from aicad import Assembly, Box, Length, Part, Pose, build, feet_ok, kg, mm
from aicad.parts import Foot, drive_data as dd


def test_the_rated_feet():
    s = dd.foot("SORBOTHANE_150_70")
    assert s.d.value == pytest.approx(38.1) and s.h.value == pytest.approx(19.05)
    assert s.load_min.to(kg) == pytest.approx(14 * 0.4536) and s.load_max.to(kg) == pytest.approx(30 * 0.4536)
    assert s.load_max.source is dd.SORBOTHANE and s.window().startswith("6.35kg to 13.6kg per foot (Sorbothane")
    n = dd.foot("Newport M-SA2-FT-70")
    assert n is dd.NEWPORT_M_SA2_FT_70 and n.screw.name == "M6" and n.load_min.to(kg) == pytest.approx(8)
    assert dd.RS_PRO_1264314.load_min is None and dd.RS_PRO_1264314.window().startswith("up to 54.6kg per foot")
    assert dd.foot("SJ5003").window().startswith("no load rating")


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(400 * mm, 300 * mm, 12 * mm)


class Weight(Part):
    process = "none"
    material = "steel"
    h: Length = 40 * mm

    def build(self):
        self.body = Box(100 * mm, 100 * mm, self.h)


class Machine(Assembly):
    """A 400 x 300 plate on feet at (+/-180, +/-130), a steel block `h` tall on it at x = `off`."""

    foot = "SORBOTHANE_150_50"
    off: Length = 0 * mm
    h: Length = 154 * mm
    n = 4

    def build(self):
        self.base = Base()
        self.weight = Weight(h=self.h).at(self.off, 0 * mm, 12 * mm)
        points = [(-180, -130), (180, -130), (180, 130), (-180, 130)] if self.n == 4 else [(-180, 0), (180, 0)]
        self.feet = Foot(self.foot).at_each([Pose(x * mm, y * mm, 0 * mm) for x, y in points])

    def checks(self):
        yield feet_ok(self)


def _feet(**attrs):
    params = {k: attrs.pop(k) for k in ("off", "h") if k in attrs}  # Length params: given, not class attributes
    return next(c for c in build(type("M", (Machine,), attrs)(**params)).checks if c.name == "feet_ok")


def test_within_the_window():
    c = _feet()
    assert c.passed and c.warns is None, c.message
    assert c.message.startswith("16.1kg on 4 feet, its centre of mass at (0.0, 0.0)mm: 4.02kg to 4.02kg per foot")
    assert "within SORBOTHANE_150_50's 3.18kg to 6.35kg per foot" in c.message


def test_an_offset_centre_of_mass_loads_the_near_feet():
    """W/n + the offset shared by each foot's lever: 16.1kg, 90.3mm off along x: 2.0kg and 6.03kg."""
    c = _feet(off=120 * mm)
    assert c.warns == "foot-load", c.message
    assert "2kg to 6.03kg per foot" in c.message and "feet[0] 2kg, feet[3] 2kg under SORBOTHANE_150_50's" in \
        c.message, c.message


def test_over_the_window_fails():
    c = _feet(h=300 * mm)
    assert not c.passed and "over SORBOTHANE_150_50's 3.18kg to 6.35kg per foot" in c.message, c.message
    assert c.message.endswith("a foot rated higher, or more feet")


def test_under_the_window_warns():
    c = _feet(foot="SORBOTHANE_150_70")
    assert c.passed and c.warns == "foot-load" and "it isolates poorly" in c.message, c.message


def test_an_unrated_foot_is_refused_naming_rated_ones():
    c = _feet(foot="SJ5023")
    assert not c.passed and c.code == "bad-check-args"
    assert "SJ5023 has no load rating (3M publishes no load rating for a Bumpon)" in c.message
    assert 'Foot("SORBOTHANE_150_70")' in c.message and 'Foot("NEWPORT_M_SA2_FT_70")' in c.message


def test_feet_in_a_line_tip():
    c = _feet(n=2)
    assert not c.passed and "2 feet stand in a line, so the machine tips" in c.message, c.message
```

- [ ] **Step 2: Run them, see them fail.**

Run: `uv run pytest tests/mech/test_r1_chains.py tests/structure/test_r1_feet.py -q`
Expected: FAIL (`cannot import name 'DragChain' from 'aicad.parts'`).

- [ ] **Step 3: The chain's data and part.** `src/aicad/parts/frame_data.py`: its docstring's sentence on the brackets ends "..., the corner brackets with Misumi's allowable loads, igus' series 08 drag chain and a generic 10x15 one (length from the stroke, L = S/2 + K)."; replace its `ITEMS` and `__all__` (Task 5's tail) with (igus' series 08 catalogue, `frame_motors_chains.md` §5):

```python
# --- drag chains ------------------------------------------------------------------------------------------------------

IGUS_08 = Source("igus E2 micro series 08", "inner height 15, outer 19.3, pitch 20; inner widths 10 to 50 (outer "
                 "+8.2); R 025, 028, 038, 048 with bend height H 69, 75, 95, 115 and add-on K 120, 130, 160, 195; "
                 "clearance H + 15", "maker", url="https://static.chipdip.ru/lib/417/DOC038417326.pdf",
                 note="igus' length for a fixed end at mid-stroke: L = S/2 + K (e-chain calculation)")
GENERIC_CHAIN = Source("a generic 10 x 15mm drag chain (VXB)", "inner 10 x 15, outer 15 x 23, R18, 'Total Bending "
                       "Height: 51 mm'", "typical",
                       url="https://vxb.com/es/products/10-x-15-mm-inner-height-by-width-drag-chain-cable",
                       note="its pitch is unpublished: a parameter (K = π·R + 2·pitch, the igus rule)")


@dataclass(frozen=True, repr=False)
class ChainSpec(_BoughtIn):
    """A cable drag chain: inner `inner_h` x `inner_w`, outer `outer_h` x `outer_w`, `pitch` per link (None:
    unpublished, a parameter), bend radius `r` (to its pitch line), bend height `bend_h` (outer to outer), `k` the
    length's add-on for its bend (None: π·R + 2·pitch); its clearance over the bend `clearance`."""

    kind: ClassVar[str] = "drag_chain"
    aliases: ClassVar[tuple[str, ...]] = ("drag chain", "cable chain", "energy chain", "e-chain", "cable carrier")

    name: str
    inner_h: Quantity
    inner_w: Quantity
    outer_h: Quantity
    outer_w: Quantity
    r: Quantity
    bend_h: Quantity
    clearance: Quantity
    pitch: Quantity | None = None
    k: Quantity | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'DragChain("{self.name}", stroke=...)' + ("" if self.pitch is not None else " (pitch=...)")

    def length(self, stroke: Quantity, pitch: Quantity | None = None) -> Quantity:
        """igus' length for a fixed end at mid-stroke, L = S/2 + K, rounded up to whole links."""
        p = (pitch or self.pitch).value
        k = self.k.value if self.k is not None else math.pi * self.r.value + 2 * p
        return Quantity(math.ceil((stroke.value / 2 + k) / p - 1e-9) * p, "length")


def _igus(width, r, h, k) -> ChainSpec:
    v = lambda x: sourced(x * mm, IGUS_08)  # noqa: E731
    return ChainSpec(f"IGUS_08_{width}_R{r}", v(15), v(width), v(19.3), v(width + 8.2), v(r), v(h), v(h + 15),
                     v(20), v(k))


IGUS_08_CHAINS = {c.name: c for w in (10, 13, 16, 20, 30, 40, 50) for c in (
    *((_igus(w, 25, 69, 120),) if w in (10, 20) else ()), _igus(w, 28, 75, 130), _igus(w, 38, 95, 160),
    _igus(w, 48, 115, 195))}
CHAIN_10X15 = ChainSpec("CHAIN_10X15_R18", *(sourced(x * mm, GENERIC_CHAIN) for x in (10, 15, 15, 23, 18, 51, 66)))
CHAINS = {**IGUS_08_CHAINS, CHAIN_10X15.name: CHAIN_10X15}


def drag_chain(name: str = "IGUS_08_20_R38") -> ChainSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in CHAINS:
        _refuse("DragChain", name, "igus series 08 (IGUS_08_<inner width>_R<radius>: widths 10, 13, 16, 20, 30, 40, "
                "50; R28, R38, R48, and R25 on 10 and 20) and CHAIN_10X15_R18", "DragChain(spec=ChainSpec(...))")
    return CHAINS[key]


ITEMS = [*EXTRUSIONS.values(), *TNUTS.values(), *BRACKETS.values(), *CHAINS.values()]
globals().update(IGUS_08_CHAINS)  # IGUS_08_20_R38 ... importable by name
__all__ = ["ALUMINIUM_6063", "BRACKETS", "BracketSpec", "CHAINS", "CHAIN_10X15", "ChainSpec", "EXTRUSIONS",
           "ExtrusionSpec", "IGUS_08_CHAINS", "TNUTS", "TNutSpec", "HFS5_2020", "HFS5_2040", "HFS5_2080", "HFS5_4040",
           "HFS6_3030", "HFS6_3060", "HNTT5_3", "HNTT5_4", "HNTT5_5", "HNTT6_5", "HNTT6_6", *BRACKETS,
           *IGUS_08_CHAINS, "bracket", "drag_chain", "extrusion", "t_nut"]
```

  `src/aicad/parts/frame.py`: its docstring names "`TNut`, `Bracket` and `DragChain`"; the imports gain `Cylinder` (`from aicad.core.features import Box, Cylinder, Extrude, Holes`), `from aicad.errors import caller_source`, and `IGUS_08_CHAINS, ChainSpec` from `frame_data`; at the end:

```python
class DragChain(Part):
    """A cable drag chain's loop (`DragChain("IGUS_08_20_R38", stroke=300*mm)`): its bend, a half ring of its outer
    section round its radius `r` (to its pitch line), in the xz plane: the lower run's end at the origin, the upper
    run's 2·r above it, both running off along -x, the bend bulging +x, `outer_w` wide across y. Its `length` (igus':
    L = S/2 + K, whole links) and `links` for the `stroke`; `pitch` for a generic chain (unpublished). Placed where
    its bend sits with the carriage built (`bend(position)`: from the fixed end along the runs, for the moving end
    `position` from mid-stroke), it rolls at half the carriage's travel: `mech.Slide(..., chains=[self.chain])`.
    The runs are not modelled (keep their tray clear): `turns` sweeps the loop. Ports `lower`, `upper` (the runs'
    ends at the bend, n -x)."""

    process = "none"
    material = "pa"  # igus PA (an envelope: a solid half ring weighs about twice the real loop's)
    spec: ChainSpec = IGUS_08_CHAINS["IGUS_08_20_R38"]
    stroke: Length = 300 * mm
    pitch: Length = 0 * mm  # 0: the spec's

    def __init__(self, name=None, **params):
        from aicad.parts.frame_data import drag_chain

        if name is not None:
            params["spec"] = drag_chain(name)
        super().__init__(**params)

    @property
    def _pitch(self):
        return self.pitch if self.pitch.value > 0 else self.spec.pitch

    @property
    def length(self):
        if self._pitch is None:
            from aicad.parts.data import PartError

            raise PartError(f"DragChain(\"{self.spec.name}\"): its pitch is unpublished: give it, pitch=15*mm",
                            source=caller_source())
        return self.spec.length(self.stroke, self._pitch)

    @property
    def links(self) -> int:
        return round(self.length.value / self._pitch.value)

    def bend(self, position) -> "Quantity":
        """How far the bend sits from the fixed end along the runs when the moving end is `position` from
        mid-stroke: (L - π·R + position)/2."""
        import math

        from aicad.core.units import Quantity, require

        p = require(position, "length", "DragChain.bend position", caller_source()).value
        return Quantity((self.length.value - math.pi * self.spec.r.value + p) / 2, "length")

    def build(self):
        s = self.spec
        r, h, w = _plain(s.r), _plain(s.outer_h), _plain(s.outer_w)
        self.ring = Cylinder(r + h / 2, w).at(0 * mm, -w / 2, r, axis="+y")
        self.ring_frame = Datum.frame(at=(0 * mm, w / 2, r), normal="+y")
        self.inner = Holes(2 * r - h).through(self.ring_frame)
        self.half_frame = Datum.frame(at=(-(r + h), 0 * mm, 2 * r + h), normal="+z")
        self.half = Extrude(Sketch.rect(2 * (r + h), 2 * w).on(self.half_frame), 2 * r + 2 * h, cut=True)
        self.lower_frame = Datum.frame(normal="-x")
        self.upper_frame = Datum.frame(at=(0 * mm, 0 * mm, 2 * r), normal="-x")
        self.port("lower", self.lower_frame, hardware=s)
        self.port("upper", self.upper_frame)
```

  `src/aicad/parts/__init__.py`: `from aicad.parts.frame import Bracket, DragChain, Extrusion, TNut`; `"DragChain"` in `__all__`.

- [ ] **Step 4: The chain on its slide, the feet's data, feet_ok's dispatch.** Apply:

```diff
--- a/src/aicad/kits/mech/slide.py
+++ b/src/aicad/kits/mech/slide.py
@@ -71,7 +71,7 @@
 
     port_name = "travel"
 
-    def __init__(self, part, along, range, *, at=None, carried=(), rides=()):
+    def __init__(self, part, along, range, *, at=None, carried=(), rides=(), chains=()):
         source = caller_source()
         if not isinstance(part, Part):
             raise GearError(f"Slide takes a child part (self.carriage), got {value_text(part)}", source=source)
@@ -96,6 +96,7 @@
         self.part, self.vector, self.at = part, vector, position
         self.carried = expand(carried, "Slide carried", source)
         self.rides = expand(rides, "Slide rides", source)
+        self.chains = _chains(chains, source)
 
     def __repr__(self) -> str:
         return f"Slide({short_name(self.part)}, {self.lo:g} to {self.hi:g}mm)"
@@ -125,6 +126,11 @@
         """The motion from where the part is built to `position` (mm along the slide)."""
         return Shift(tuple(round((position - self.at) * c, 12) + 0.0 for c in self.vector), frame=self.frame)
 
+    def half(self, position: float) -> Shift:
+        """A drag chain's loop's motion (R1): half the part's, from where it is built (a chain fixed at mid-stroke
+        rolls its loop at half the carriage's speed: igus)."""
+        return Shift(tuple(round((position - self.at) * c / 2, 12) + 0.0 for c in self.vector), frame=self.frame)
+
     def label(self, position: float) -> str:
         return f"{short_name(self.part)} at {position:g}mm"
 
@@ -133,8 +139,24 @@
         source = caller_source()
         p = require(position, "length", "Slide.to position", source).value
         self.check(p, "Slide.to", source)
-        move = self.shift(p)
-        return Moved(self.label(p), tuple((m, move) for m in self.moving), (self,))  # A1: held to its export
+        move, half = self.shift(p), self.half(p)
+        return Moved(self.label(p), (*((m, move) for m in self.moving), *((c, half) for c in self.chains)),
+                     (self,))  # A1: held to its export
+
+
+def _chains(chains, source) -> tuple:
+    """`Slide(chains=)` (R1): the drag chains whose loop the slide rolls at half its travel (`aicad.parts.DragChain`
+    children of the slide's own assembly)."""
+    if not chains:
+        return ()
+    from aicad.parts.frame import DragChain
+
+    out = expand(chains if isinstance(chains, (list, tuple)) else (chains,), "Slide chains", source)
+    for c in out:
+        if not isinstance(c, DragChain):
+            raise GearError(f"Slide chains takes aicad.parts.DragChain children (their loop rolls at half the slide's "
+                            f"travel), got {value_text(c)}", source=source)
+    return out
 
 
 def _ends(supports, coupler, source) -> tuple:

--- a/src/aicad/kits/mech/checks.py
+++ b/src/aicad/kits/mech/checks.py
@@ -405,8 +405,9 @@
 
 def _slide_turns(assembly, slide, steps, over, also, name, source, allow=()) -> RigidSweep:
     """`turns(self, slide)`: its part and carried parts along `slide.vector`, from the range's low end to its high
-    (or from where it is built, `over` further), against every still unit (`_units`) but its rides."""
-    _children(assembly, slide.moving, "slide", source, motion=slide)
+    (or from where it is built, `over` further), against every still unit (`_units`) but its rides; a drag chain's
+    loop on it (R1, `Slide(chains=)`) at half its travel, against them and the still units."""
+    _children(assembly, (*slide.moving, *slide.chains), "slide", source, motion=slide)
     if over is None:
         p0, p1 = slide.lo, slide.hi
     else:
@@ -422,11 +423,12 @@
 
     def at(t: float):
         p = p0 + t * (p1 - p0)
-        move = slide.shift(p)
-        return slide.label(round(p, 6)), tuple((m, move) for m in slide.moving)
-
-    extra = _also(also, assembly, source, set(slide.moving))
-    sweep = _stroke(assembly, slide.moving, (), at, n, abs(p1 - p0), extra, slide.rides,
+        move, half = slide.shift(p), slide.half(p)
+        return slide.label(round(p, 6)), (*((m, move) for m in slide.moving), *((c, half) for c in slide.chains))
+
+    extra = _also(also, assembly, source, {*slide.moving, *slide.chains})
+    chained = tuple((c, m) for c in slide.chains for m in _leaves(slide.moving) if m not in _leaves(slide.rides))
+    sweep = _stroke(assembly, (*slide.moving, *slide.chains), (), at, n, abs(p1 - p0), extra + chained, slide.rides,
                     name if name is not None else f"turns({short_name(slide.part)})", source)
     return dataclasses.replace(sweep, allow=allow, named=sweep.named + _allowed_parts(allow)) if allow else sweep
 
@@ -698,15 +700,18 @@
 
 def _relative(a, b, slides, deform) -> frozenset:
     """The slides along which `a` and `b` move apart (G2b): those that move one and not the other; a belt also
-    deforms along each slide that moves some of its wraps and clamps but not all (`deform`)."""
+    deforms along each slide that moves some of its wraps and clamps but not all (`deform`); a drag chain's loop (R1,
+    `Slide(chains=)`) moves at half its slide's speed, so apart from that slide's parts as well as from still ones."""
     def moved(p):
         return frozenset(k for k, s in enumerate(slides)
-                         if p in _leaves(s.moving) or (p in deform and k in deform[p][0]))
+                         if p in _leaves(s.moving) or p in s.chains or (p in deform and k in deform[p][0]))
 
     def bent(p):
         return deform[p][1] if p in deform else frozenset()
 
-    return (moved(a) ^ moved(b)) | bent(a) | bent(b)
+    halves = frozenset(k for k, s in enumerate(slides) for p in (a, b) if p in s.chains
+                       and (b if p is a else a) in _leaves(s.moving))
+    return (moved(a) ^ moved(b)) | bent(a) | bent(b) | halves
 
 
 class _Grid:
@@ -727,10 +732,12 @@
     def moves(self, part, i: int = 0) -> float:
         """How fast `across[i]` moves `part`, per mm of its own travel: 1 for a part it moves (a pattern: any of its
         instances; a belt it moves whole: G2b final fixes, a belt rigid with the first-listed slide was never swept
-        against still parts), else 0."""
+        against still parts), 0.5 for a drag chain's loop on it (R1), else 0."""
         slide = self.across[i]
         if any(part is b for b in self.rigid[i]):
             return 1.0
+        if part in slide.chains:
+            return 0.5
         items = part.instances if isinstance(part, PartPattern) else (part,)
         return 1.0 if any(p in _leaves(slide.moving) for p in items) else 0.0
 
@@ -755,10 +762,10 @@
     enter the part up to `depth`."""
     from aicad.kits.mech.belt import Belt
 
-    moving = tuple(dict.fromkeys(p for s in slides for p in _leaves(s.moving)))  # A1: a sub-assembly's parts
+    moving = tuple(dict.fromkeys(p for s in slides for p in (*_leaves(s.moving), *s.chains)))
     for s in slides:
-        _children(assembly, s.moving, "slide", source, motion=s)
-    rides = {(id(m), id(r)) for s in slides for m in _leaves(s.moving) for r in _leaves(s.rides)}
+        _children(assembly, (*s.moving, *s.chains), "slide", source, motion=s)
+    rides = {(id(m), id(r)) for s in slides for m in (*_leaves(s.moving), *s.chains) for r in _leaves(s.rides)}
     units = _units(assembly)
     belts = [c for c in units if isinstance(c, Belt)]
     deform = {}
@@ -821,13 +828,16 @@
 
 def _moves_at(slides, positions) -> dict:
     """Each moving unit's motion with the slides at `positions` (mm), by id: the sum of the slides that move it (A1:
-    of those in one frame; slides of two sub-assemblies, whose axes differ, composed)."""
+    of those in one frame; slides of two sub-assemblies, whose axes differ, composed); a drag chain's loop half its
+    slide's (R1)."""
     from aicad.checks import Composed, sum_shifts
 
     out = {}
     for s, p in zip(slides, positions):
         for m in s.moving:
             out.setdefault(id(m), (m, []))[1].append(s.shift(p))
+        for c in s.chains:
+            out.setdefault(id(c), (c, []))[1].append(s.half(p))
     moves = {}
     for key, (m, shifts) in out.items():
         parts = sum_shifts(shifts)

--- a/src/aicad/kernel/measure.py
+++ b/src/aicad/kernel/measure.py
@@ -335,6 +347,10 @@
             for s in decl.supports:
                 _child(node, s.target.owner if isinstance(s.target, Port) else s.target, decl)
             return measure_holds(view(node), decl, profile, declared or [], _MASS.get() or MassReader(node, profile))
+        if type(decl).__name__ == "FeetOk":  # R1: the machine's weight over its rated feet
+            from aicad.kernel.feet import measure_feet
+
+            return measure_feet(node, decl, profile)
         if isinstance(decl, BeltRule):  # G2b
             from aicad.checks import _MASS
             from aicad.kernel.belt_checks import measure_belt_rule

--- a/src/aicad/parts/drive_data.py
+++ b/src/aicad/parts/drive_data.py
@@ -143,6 +143,20 @@
                         "#10 M5", "typical",
                         note="assumed: the research's reading of the through holes (a #4 is 2.84mm, so an M3 passes "
                              "only a 3.2 hole); #10 as M5 is a guess")
+SORBOTHANE = Source("Sorbothane isolation hemisphere (PSA)", "load range per hemisphere, 50 and 70 duro; 'expect a "
+                    "20 to 30% deflection when statically loaded'", "maker",
+                    url="https://www.sorbothane.com/sorbothane-products/standard-industrial-products/product/"
+                        "isolation-hemisphere-with-psa/",
+                    note="lb converted at 0.4536kg; under the window it isolates poorly, over it it bottoms out")
+NEWPORT_FOOT = Source("Newport M-SA2-FT-70 Sorbothane foot", "70 duro, M6 thread, 25.4mm tall, Ø38.1 base, 8 to 12kg "
+                      "per mount", "maker", url="https://www.newport.com/p/M-SA2-FT-70")
+RS_PRO_MOUNT = Source("RS PRO cylindrical anti-vibration mount 1264314", "30 x 30mm, M8, 60 Shore A, 54.56kg "
+                      "compression", "typical", url="https://uk.rs-online.com/web/p/anti-vibration-mounts/1264314",
+                      note="a reseller's search summary; no lower bound: so stiff a mount damps rather than isolates "
+                           "at a desktop machine's load")
+BUMPON_UNRATED = Source("3M Bumpon product pages", "hardness and size; 'high load-bearing capacity', no number",
+                        "maker", url="https://www.3m.com/3M/en_US/p/dc/v000057377/",
+                        note="3M publishes no load rating for a Bumpon")
 ARDUINO = Source("Arduino Uno R3 datasheet (A000066)", "§5.4: 68.58 x 53.34, 4 x Ø3.20 holes", "maker",
                  url="https://docs.arduino.cc/resources/datasheets/A000066-datasheet.pdf",
                  note="NopSCADlib's ArduinoUno3 agrees; a CNC Shield V3 has the same footprint")
@@ -614,9 +628,12 @@
 
 @dataclass(frozen=True, repr=False)
 class FootSpec(_BoughtIn):
-    """A bumper foot: `family` "dome", "cylinder" or "square" (a 3M Bumpon, self-adhesive: `d` across, `h` tall) or
+    """A bumper foot: `family` "dome", "cylinder" or "square" (a 3M Bumpon, self-adhesive: `d` across, `h` tall),
     "screw" (a Keystone recessed bumper: a `d` x `h` cylinder, a `cb_d` x `cb_depth` counterbore from its bottom for
-    the head, a `hole_d` hole for its `screw`)."""
+    the head, a `hole_d` hole for its `screw`), "hemisphere" (a Sorbothane hemisphere, self-adhesive) or "stud" (a
+    mount with a threaded stud up, its `screw`, into a tapped hole of the part it holds). R1: `load_min`/`load_max`
+    (masses) are its load window per foot, the maker's; None where none is published (a Bumpon: `feet_ok` names
+    it unrated)."""
 
     kind: ClassVar[str] = "foot"
     aliases: ClassVar[tuple[str, ...]] = ("foot", "feet", "bumper", "bumper foot", "bumpon", "rubber foot")
@@ -629,14 +646,27 @@
     cb_depth: Quantity | None = None
     hole_d: Quantity | None = None
     screw: Bolt | None = None
+    load_min: Quantity | None = None
+    load_max: Quantity | None = None
     source: str = field(default="", compare=False)
 
     @property
     def part(self) -> str:
         return f'Foot("{self.name}")'
 
+    def window(self) -> str:
+        """`"6.35kg to 13.6kg per foot (Sorbothane ...)"`, or `"no load rating (3M ...)"`."""
+        if self.load_max is None:
+            return f"no load rating ({BUMPON_UNRATED.note})"
+        lo = f"{self.load_min.value / 1000:.3g}kg to " if self.load_min is not None else "up to "
+        return f"{lo}{self.load_max.value / 1000:.3g}kg per foot ({self.load_max.source.title})"
+
     def extra(self) -> dict:
-        return {"screw": f"{self.screw.name} ({KEYSTONE_SCREW.where})"} if self.screw is not None else {}
+        out = {"load": self.window()}
+        if self.screw is not None:
+            out["screw"] = (f"{self.screw.name} ({KEYSTONE_SCREW.where})" if self.family == "screw" else
+                            f"{self.screw.name} stud, into a tapped hole of the part it holds")
+        return out
 
 
 _BUMPON = {"SJ5382": ("dome", 6.4, 1.9), "SJ5302": ("dome", 7.9, 2.2), "SJ5306": ("dome", 9.5, 3.8),
@@ -653,16 +683,37 @@
              "726": (27.0, 11.1, 11.9, 5.9, 5.1, M5), "727": (14.3, 9.5, 5.5, 4.7, 2.9, M2_5),
              "728": (19.1, 11.1, 6.7, 6.4, 3.8, M3), "729": (23.8, 15.9, 9.1, 8.3, 4.4, M4)}
 KEYSTONE_FEET = {n: FootSpec(n, "screw", *_s(v[:5], KEYSTONE), screw=v[5]) for n, v in _KEYSTONE.items()}
-FEET = {**BUMPONS, **KEYSTONE_FEET}
+# R1: rated feet. Sorbothane's hemispheres (diameter in inches, height half of it) at 50 and 70 duro, lb per foot
+_SORBOTHANE = {(1.5, 50): (7, 14), (1.75, 50): (12, 19), (2.0, 50): (17, 24), (2.25, 50): (31, 42), (2.5, 50): (45, 60),
+               (1.5, 70): (14, 30), (1.75, 70): (15, 27), (2.0, 70): (25, 38), (2.25, 70): (38, 52), (2.5, 70): (60, 80)}
+LB = 0.4536  # kg per lb
+
+
+def _sorbothane(d_in: float, duro: int, lo_lb: float, hi_lb: float) -> FootSpec:
+    d = d_in * 25.4
+    return FootSpec(f"SORBOTHANE_{round(d_in * 100)}_{duro}", "hemisphere", sourced(d * mm, SORBOTHANE),
+                    sourced(d / 2 * mm, SORBOTHANE), load_min=sourced(lo_lb * LB * kg, SORBOTHANE),
+                    load_max=sourced(hi_lb * LB * kg, SORBOTHANE))
+
+
+SORBOTHANE_FEET = {f.name: f for f in (_sorbothane(d, duro, lo, hi) for (d, duro), (lo, hi) in _SORBOTHANE.items())}
+NEWPORT_M_SA2_FT_70 = FootSpec("NEWPORT_M_SA2_FT_70", "stud", *_s((38.1, 25.4), NEWPORT_FOOT), screw=M6,
+                               load_min=sourced(8 * kg, NEWPORT_FOOT), load_max=sourced(12 * kg, NEWPORT_FOOT))
+RS_PRO_1264314 = FootSpec("RS_PRO_1264314", "stud", *_s((30, 30), RS_PRO_MOUNT), screw=M8,
+                          load_max=sourced(54.56 * kg, RS_PRO_MOUNT))
+RATED_FEET = {**SORBOTHANE_FEET, NEWPORT_M_SA2_FT_70.name: NEWPORT_M_SA2_FT_70, RS_PRO_1264314.name: RS_PRO_1264314}
+globals().update(SORBOTHANE_FEET)  # SORBOTHANE_150_70 ... importable by name
+FEET = {**BUMPONS, **KEYSTONE_FEET, **RATED_FEET}
 globals().update({name: spec for name, spec in BUMPONS.items()})  # SJ5003 ... importable by name
 globals().update({f"KEYSTONE_FOOT_{n}": spec for n, spec in KEYSTONE_FEET.items()})
 
 
 def foot(name: str = "SJ5003") -> FootSpec:
-    key = name.strip().upper().removeprefix("KEYSTONE").strip("_ ") if isinstance(name, str) else None
+    key = (name.strip().upper().replace("-", "_").replace(" ", "_").removeprefix("KEYSTONE").strip("_ ")
+           if isinstance(name, str) else None)
     if key not in FEET:
-        _refuse("Foot", name, f"3M Bumpons {', '.join(BUMPONS)} and Keystone feet {', '.join(KEYSTONE_FEET)}",
-                "Foot(spec=FootSpec(...))")
+        _refuse("Foot", name, f"3M Bumpons {', '.join(BUMPONS)}, Keystone feet {', '.join(KEYSTONE_FEET)} and "
+                f"rated feet {', '.join(RATED_FEET)}", "Foot(spec=FootSpec(...))")
     return FEET[key]
 
 
```

  and:
  - `drive_data.py`'s imports: `from aicad.catalog import M2_5, M3, M4, M5, M6, M8, Bolt` and `kg` from `aicad.core.units`; `__all__` gains `"RATED_FEET", "SORBOTHANE_FEET", *SORBOTHANE_FEET, "NEWPORT_M_SA2_FT_70", "RS_PRO_1264314",` (`ITEMS` already takes `*FEET.values()`).
  - `boards.py`, `Foot`'s docstring: "... a Keystone screw-on foot a cylinder with its screw's hole and, from its bottom, the counterbore its head sits in; a Sorbothane hemisphere its d x h envelope (self-adhesive); a stud mount (Newport, RS PRO) its d x h body, its stud's thread its spec's `screw` (the part it holds is tapped for it). A rated foot's spec carries its load window (`feet_ok`)."

- [ ] **Step 5: feet_ok.** `src/aicad/structure/feet.py`:

```python
"""`feet_ok` (R1 spec §2): a machine's weight shared over its feet, each foot's share against its load window (the
maker's: Sorbothane, Newport, RS PRO; `aicad.parts.drive_data.RATED_FEET`). The kernel measures it
(`aicad.kernel.feet`): the built machine's mass and centre of mass, each `aicad.parts.Foot`'s contact point, the
shares of equal-stiffness feet under a rigid machine. Pure Python."""
from dataclasses import dataclass

from aicad.checks import Declaration
from aicad.core.graph import ModelError
from aicad.core.part import Assembly
from aicad.core.units import value_text
from aicad.errors import caller_source

__all__ = ["FeetOk", "feet_ok"]


@dataclass(frozen=True, eq=False)
class FeetOk(Declaration):
    """`feet_ok(self)`'s declaration: `machine`, the assembly standing on its feet (the checking part)."""

    machine: object = None

    def default_name(self) -> str:
        return "feet_ok"


def feet_ok(machine, *, name: str | None = None) -> FeetOk:
    """The machine's weight over its feet (every `aicad.parts.Foot` below it, at any depth): each foot's share,
    for equal-stiffness feet under a rigid machine (W/n plus the centre of mass's offset shared by each foot's
    lever), within its load window. Over the window fails (a larger foot, or more); under it warns `foot-load`
    (it isolates poorly: Sorbothane's 20 to 30% deflection); a foot with no rating (a 3M Bumpon) is refused,
    naming rated feet. Yield it in the machine's own checks(): `yield feet_ok(self)`."""
    source = caller_source()
    if not isinstance(machine, Assembly):
        raise ModelError(f"feet_ok takes the machine standing on its feet, feet_ok(self) in its checks(), got "
                         f"{value_text(machine)}", code="bad-check-args", source=source)
    return FeetOk(machine, name=name, source=source)
```

  `src/aicad/kernel/feet.py`:

```python
"""`feet_ok` measured (R1 spec §2): the machine's weight (its bodies' masses, `kernel.mass`) at its centre of mass,
shared over its feet (`aicad.parts.Foot` units below it, `kernel.access._feet`) as equal-stiffness springs under a
rigid machine: R_i = W (1/n + d_i · A⁻¹ e), d_i a foot's offset from the feet's centroid, A = Σ d_i d_iᵀ, e the
centre of mass's offset. Feet in a line, or a share below zero (the machine lifts off a foot), fail."""
from aicad.checks import FAIL, PASS, Input
from aicad.core.graph import ModelError
from aicad.core.units import Quantity
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import bounds
from aicad.kernel.mass import mass_and_centre
from aicad.parts import drive_data as dd

G = dd.G.value / 1000  # m/s², N per kg

RATED = ('rated feet: a Sorbothane hemisphere (Foot("SORBOTHANE_150_70"), 6.35kg to 13.6kg per foot; '
         'Foot("SORBOTHANE_200_70"), 11.3kg to 17.2kg) or a Newport mount (Foot("NEWPORT_M_SA2_FT_70"), 8kg to '
         '12kg, M6 stud)')


def _kg(newtons: float) -> str:
    return f"{newtons / G:.3g}kg"


def _c(v: float) -> str:
    return f"{v:.1f}" if abs(v) >= 0.05 else "0.0"


def shares(points, centre) -> list[float] | None:
    """Each foot's fraction of the weight at `centre` (x, y) over feet at `points` [(x, y)], equal stiffness under a
    rigid machine; None when the feet stand in a line (or are fewer than three)."""
    n = len(points)
    if n < 3:
        return None
    mx, my = sum(p[0] for p in points) / n, sum(p[1] for p in points) / n
    d = [(x - mx, y - my) for x, y in points]
    axx, axy, ayy = sum(u * u for u, _ in d), sum(u * v for u, v in d), sum(v * v for _, v in d)
    det = axx * ayy - axy * axy
    if det <= 1e-9 * max(axx, ayy) ** 2:
        return None
    ex, ey = centre[0] - mx, centre[1] - my
    ax, ay = (ayy * ex - axy * ey) / det, (axx * ey - axy * ex) / det
    return [1 / n + u * ax + v * ay for u, v in d]


def measure_feet(node: Built, decl, profile):
    from aicad.checks import short_name
    from aicad.kernel.access import _feet
    from aicad.kernel.measure import _result

    path = node.part.path
    if decl.machine is not node.part:
        raise ModelError(f"feet_ok({short_name(decl.machine)}) checks the machine it is yielded in: yield "
                         f"feet_ok(self) in that machine's checks()", path=path, code="bad-check-args")
    feet = _feet(node)
    if not feet:
        raise ModelError(f"{path} stands on no aicad.parts.Foot: add {RATED}", path=path,
                         code="bad-check-args")
    unrated = sorted({f.part.spec.name for f in feet if f.part.spec.load_max is None})
    if unrated:
        raise ModelError(f"{', '.join(unrated)} has no load rating ({dd.BUMPON_UNRATED.note}), so its "
                         f"load cannot be checked: {RATED}", path=path, code="bad-check-args")
    grams, centre = mass_and_centre([node], profile)
    weight = grams / 1000 * G
    names, points = [], []
    for f in sorted(feet, key=lambda u: u.part.path):
        x0, y0, _, x1, y1, _ = bounds(f.shape)
        names.append(f.part.path.removeprefix(path + "."))
        points.append(((x0 + x1) / 2, (y0 + y1) / 2))
    where = f"its centre of mass at ({_c(centre[0])}, {_c(centre[1])})mm"
    inputs = [Input("mass", Quantity(grams, "mass"), "measured", "its bodies' volumes times their densities"),
              Input("feet", str(len(feet)), "measured", ", ".join(names))]
    fractions = shares(points, centre)
    if fractions is None:
        return _result(node, decl, FAIL, f"{path}'s {len(feet)} feet stand in a line, so the machine "
                       f"tips: at least three feet not in a line, round {where}", inputs=inputs)
    loads = [weight * s for s in fractions]
    lifted = [n for n, r in zip(names, loads) if r < 0]
    if lifted:
        return _result(node, decl, FAIL, f"{where} lies outside its feet: {', '.join(lifted)} lift off "
                       f"(the machine tips): move the feet out round the centre of mass, or add one under it",
                       inputs=inputs)
    feet = sorted(feet, key=lambda u: u.part.path)
    over, under = {}, {}
    for n, f, r in zip(names, feet, loads):
        s = f.part.spec
        if r > s.load_max.value / 1000 * G:
            over.setdefault(s.name, []).append(f"{n} {_kg(r)}")
        elif s.load_min is not None and r < s.load_min.value / 1000 * G:
            under.setdefault(s.name, []).append(f"{n} {_kg(r)}")
    lo, hi = min(loads), max(loads)
    shared = (f"{_kg(weight)} on {len(feet)} feet, {where}: {_kg(lo)} to {_kg(hi)} per foot (equal-stiffness feet "
              f"under a rigid machine)")

    def listed(found, word):
        return "; ".join(f"{', '.join(fs)} {word} {name}'s {dd.FEET[name].window()}" for name, fs in found.items())

    if over:
        return _result(node, decl, FAIL, f"{shared}; {listed(over, 'over')}: a foot rated higher, or more feet",
                       Quantity(hi / G * 1000, "mass"), inputs=inputs)
    if under:
        return _result(node, decl, PASS, f"{shared}; {listed(under, 'under')}: it barely deflects, so it isolates "
                       f"poorly (Sorbothane: 20 to 30% deflection under load): a smaller or softer foot, or fewer "
                       f"feet", Quantity(lo / G * 1000, "mass"), warns="foot-load", inputs=inputs)
    specs = sorted({f.part.spec.name for f in feet})
    return _result(node, decl, PASS, f"{shared}, within " + ", ".join(f"{n}'s {dd.FEET[n].window()}" for n in specs),
                   Quantity(hi / G * 1000, "mass"), inputs=inputs)
```

  `src/aicad/structure/__init__.py`: `from aicad.structure.feet import FeetOk, feet_ok`; `"FeetOk"`, `"feet_ok"` in `__all__`. `src/aicad/__init__.py`: `"feet_ok"` joins `("Load", "Support", "holds")` in `_LAZY` (`aicad.structure`) and `__all__`. `src/aicad/diagnostics.py`, `ALLOWABLE`, after Task 8's two: `# R1: a foot loaded under its window (it isolates poorly)` and `"foot-load",`. Main spec §4.2, after Task 8's `stall-thrust`:

```markdown
- `foot-load` (warning, allowable: a passing `feet_ok` (R1)): a foot loaded under its maker's load window (Sorbothane: 20 to 30% deflection under load), so it isolates poorly; a smaller or softer foot, or fewer feet.
```

- [ ] **Step 6: The pins.**
  - `tests/parts/test_drive_data.py:159`:

```python
    # R1 Task 10: a foot's catalog line names its load window, or that it has none
    assert dd.foot("720").extra()["screw"].startswith("M3 (")
    assert dd.foot("SJ5003").extra() == {"load": "no load rating (3M publishes no load rating for a Bumpon)"}
```

  - `tests/kernel/test_m2d_lints.py:441`: Task 8's comment becomes `# R1: warnings from drives' thrust and holding rules (Task 8) and feet_ok (Task 10), not lints` and `"foot-load"` joins `"stall-thrust", "backdrives"`.
  - `tests/test_e1_discovery.py:61`: `# R1 Task 10: and feet_ok` and `assert "structure (aicad.structure: loads, supports, holds): feet_ok, holds, Load, Support" in text`.

- [ ] **Step 7: Run the tests.**

Run: `uv run pytest tests/mech/test_r1_chains.py tests/structure/test_r1_feet.py tests/parts/test_drive_data.py tests/parts/test_drive_bodies.py tests/parts/test_drive_catalog.py tests/mech/test_r1_turns.py tests/mech/test_turns.py tests/mech/test_two_axes.py tests/mech/test_slide.py tests/reach/test_a1_desk.py tests/kernel/test_m2d_lints.py tests/test_e1_discovery.py tests/test_meta.py tests/test_plotter.py -q`
Expected: PASS.

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/parts/frame_data.py src/aicad/parts/frame.py src/aicad/parts/__init__.py src/aicad/kits/mech/slide.py \
  src/aicad/kits/mech/checks.py src/aicad/parts/drive_data.py src/aicad/parts/boards.py src/aicad/structure/feet.py \
  src/aicad/kernel/feet.py src/aicad/structure/__init__.py src/aicad/__init__.py src/aicad/kernel/measure.py \
  src/aicad/diagnostics.py docs/superpowers/specs/2026-09-26-aicad-design.md tests/mech/test_r1_chains.py \
  tests/structure/test_r1_feet.py tests/parts/test_drive_data.py tests/kernel/test_m2d_lints.py tests/test_e1_discovery.py
git commit -m "R1 Task 10: drag chains rolling at half their slide's travel; rated feet and feet_ok

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 11: examples/router (model: opus)

**Files:**
- Create: `examples/router/` — `project.toml`, `.gitignore`, `lib/__init__.py`, `lib/stage.py`, `lib/router_parts.py`, `parts/router.py`.
- Create: `tests/test_router.py`.
- Edit (pins, pre-ratified: the examples' registry gains the router): `tests/test_m2c_examples.py` (`PROJECTS` and `test_the_examples_are_exactly_these`' set gain `"router"`, each with the comment `# R1 Task 11: the router`).
- Run also: `tests/test_m2c_examples.py`.

**Interfaces:**
- *Consumes:* everything of Tasks 1 to 10.
- *Produces:* `examples.router`'s `lib.stage.Stage` (an `Assembly`, the one class all three axes are), `YStage`, `XStage`, `ZStage`; `parts.router.Router` (`__main_part__`), its children `base`, `feet`, `y`, `x`, the gantry's plates, the controller's tray and board.

Decision 35 holds the why. The design is the router probe's (`docs/superpowers/practice/router-probe/project/`: a moving table on Y, a fixed gantry carrying X, Z on X's plate, 300 x 300 x 80mm, 6061 plates), rebuilt on R1's bought parts; its sizes are a starting point. **When a check fails, change the design until it passes and say so in the docstring; if aicad is wrong, stop and report it.**

- [ ] **Step 1: The project.** `examples/router/project.toml`:

```toml
[project]
process = "cnc"
material = "aluminium_6061"
```

  `examples/router/.gitignore`: `out/` and `.aicad/` on two lines (as every example's). `lib/__init__.py` empty.

- [ ] **Step 2: The stage.** `lib/stage.py`: the probe's `lib/stage.py` (its `Bed`, `Plate`, `MotorPlate`, `Stage` and their layout constants), with its bought parts replaced by aicad's (the probe's `lib/bought.py` goes, every size it assumed now catalogued):

```python
from aicad import *
from aicad import hole
from aicad.kits import mech
from aicad.parts import BallNut, BallScrew, Carriage, Coupler, EndSupport, Nema, Rail, screw_data

BK, BF = screw_data.BK10, screw_data.BF10
AXIS_H = BK.centre_h          # 22mm: the BK10's and BF10's bore over their base (THK's h1), not the probe's assumed 22
# ... and the probe's cross-section constants (RIB_W, TRENCH_DEPTH, FLOOR, DEPTH, AXIS_Z, CARRIAGE_TOP, PLATE_T, ...)


class Stage(Assembly):
    """One ball-screw axis in its own frame (the travel along +x, the rails' plane at z = 0): a 6061 bed, two MGN12
    rails on it, four MGN12H carriages under the moving plate, an SFU1204 on a BK10 (motor end) and a BF10, its
    DIN 69051 nut under the plate, a Misumi 25mm slit coupler (2N·m) to a NEMA 23 on its plate. Placed three times
    (Y, X, Z); it exports its travel and the parts the router checks."""

    stroke: Length = 300 * mm
    pos: Length = 0 * mm
    # ... and the probe's own: cs, rail_len, rail_y, screw_len, plate_len, plate_width, mp_t, left_ext
    model = "23HS22-2804S"
    accel = 1000 * mm / s ** 2
    speed = 100 * mm / s
    cut = 30 * N        # the cutting force designed to (the docstring has cutting_force's working): stated, never a default
    counter = None      # a counterbalance's lift along the slide (Z: a gas strut)

    def build(self):
        lay = self.layout()
        self.bed = self.make_bed(lay)
        self.mplate = self.make_motor_plate(lay)
        self.rails = Rail("MGN12", self.rail_len).at_each(
            [Pose(-self.rail_len / 2, y, 0 * mm) for y in (self.rail_y, -self.rail_y)])
        self.carriages = Carriage("MGN12H").at_each(
            [Pose(self.pos + sx * self.cs / 2, sy * self.rail_y, 0 * mm) for sy in (-1, 1) for sx in (-1, 1)])
        self.plate = self.make_plate().at(self.pos, 0 * mm, 0 * mm)
        self.bk = EndSupport("BK10").at(lay["x_bk"], 0 * mm, -TRENCH_DEPTH, turn=-90 * deg)
        self.screw = BallScrew("SFU1204", self.screw_len)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut("SFU1204")
        joint(self.plate.flange_seat, self.nut.flange)
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)
        self.motor = Nema(23, model=self.model)
        joint(self.coupler.seat_a, self.motor.shaft_tip)
        self.extras(lay)
        self.slide = mech.Slide(self.plate, along="+x", range=(-self.stroke / 2, self.stroke / 2), at=self.pos,
                                carried=[self.carriages, self.nut, *self.extra_carried()],
                                rides=[self.rails, self.screw], chains=self.chains())
        self.pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        self.port("travel", self.slide)
        for name in ("bed", "plate", "motor", "mplate", "rails", "carriages", "screw", "nut", "bk", "bf",
                     "coupler"):
            self.port(name, getattr(self, name))
        self.extra_ports()

    def checks(self):
        yield mech.drives(self.motor, self.slide, via=self.pair, accel=self.accel, speed=self.speed, supply=48,
                          force=self.cut, counter=self.counter)
        yield mech.turns(self, self.slide)
        for rail, taps in ((self.rails[0], self.bed.taps_a), (self.rails[1], self.bed.taps_b)):
            yield screw_fits(M3, 10 * mm, through=rail.holes, into=taps)     # HIWIN's Ø3.5, by engagement
        for i in range(4):
            yield screw_fits(M3, 10 * mm, through=getattr(self.plate, f"cscrews{i}"), into=self.carriages[i].taps)
        yield screw_fits(M4, 16 * mm, through=self.nut.holes, into=self.plate.flange_taps)  # the nut's six
        yield screw_fits(M6, 35 * mm, through=self.bk.holes, into=self.bed.bk_taps)        # Ø6.6 under Ø10.8 x 5
        yield screw_fits(M6, 35 * mm, through=self.bf.holes, into=self.bed.bf_taps)
        yield screw_fits(M4, 16 * mm, through=self.motor.screw_holes, into=self.mplate.motor_taps)  # Ø5.0: M4
        ends = any_of([self.slide.to(p) for p in (-self.stroke / 2, 0 * mm, self.stroke / 2)])
        yield reach(self.rails[0].screws, at=ends)
        yield reach(self.rails[1].screws, at=ends)
        yield reach(self.nut.holes, tool=ball_key(), at=ends)
        yield reach(self.bk.holes)
        yield reach(self.bf.holes)
        yield reach(self.motor.screw_holes)
        yield reach([self.coupler.set_a, self.coupler.set_b], at=ends)
        yield from self.extra_checks()
```

  The rest of `lib/stage.py` is the probe's, changed so: `Bed` gains the BK10's and BF10's M6 taps (`bk_taps`, `bf_taps`: `hole.tapped(M6)`, 12mm deep, at the units' four holes, 46 across and 13 along, `screw_data.BK10.pitch`, `.pitch_along`) in the trench floor in place of the M5 pairs, its trench deep enough for the BK10 (39mm tall, its axis 22mm up); `Plate`'s flange taps become the ball nut's six `hole.tapped(M4)` at `BallNut`'s pattern (`screw_data.NUT_1204.pattern()`, PCD 32) round a bore for the Ø24 body; `MotorPlate`'s motor taps become `hole.tapped(M4)` (NEMA 23's M4); the layout (`layout()`: the BK10's and BF10's places, the screw's length) is read off the placed parts (`aicad measure`), not the probe's `K_MF` arithmetic. The coupler's set ports face the open side (`joint(..., turn=)` as the probe's `COUPLER_TURN`). Hooks the subclasses fill: `make_bed`, `make_plate`, `make_motor_plate`, `extras`, `extra_carried`, `extra_ports`, `extra_checks`, `chains` (default `()`).

- [ ] **Step 3: The three axes.** As the probe's `YStage`, `ZStage`, `XStage` (its `parts/router.py`), with:
  - `YStage`: the table (340 x 340, its M6 grid and spoilboard taps) carrying the MDF spoilboard (`process = "cnc"`, `material = "mdf"`, built in) and nothing else; `cut = 30 * N`; its `extra_checks` the spoilboard's screws (`screw_fits(M5_FLAT, ...)`, `reach`).
  - `ZStage` (stroke 80mm): `model = "23HS22-2804S"`, `counter = 40 * N` (a gas strut's lift, bought and not modelled: say so; its weight along Z is about 30N with the spindle, so `drives`' holding rule passes and the torque rule subtracts it) and `speed = 20 * mm / s`. Its plate's cradle clamps the spindle: `Spindle("DC52_500W", nose=45 * mm)` (the nose is a parameter: no maker publishes it; the docstring says "measure yours"), its clamp band in the cradle's Ø52 bore (`joint(self.plate.saddle, self.spindle.clamp)` or `.at()` from the plate's measured bore), and the cutter `EndMill("C3D_201", collet="ERM11")` (Carbide 3D's 1/4in two-flute, the catalog's nearest to the brief's 6mm; the DC52's ER11 mini nut) in its collet: `joint(self.spindle.nut, self.cutter.nut)`. It exports `spindle`, `cutter`, `cap_a`, `cap_b`.
  - `XStage` (on the gantry's beam): carries the `ZStage` (`.at(..., turn=90 * deg)`, as the probe's) and an igus chain, `DragChain("IGUS_08_20_R38", stroke=300 * mm)` placed with its bend at `chain.bend(self.pos)` from its fixed end at mid-stroke on the beam, its loop in `chains()`; it exports `z`, `ztravel` (`self.z.travel`), `cutter` (`self.z.cutter`), `spindle` (`self.z.spindle`), `chain`.
  - The cut each stage states is in its docstring with `cutting_force`'s working: `cutting_force("hardwood", EndMill("C3D_201"), fz=0.05 * mm, ap=3 * mm, ae=6.35 * mm)` gives 26N (the research's slot, kc 273 ±40%); 30N is the design point stated ("25 to 30N wood roughing with 1/4in tools").

- [ ] **Step 4: The router.** `parts/router.py`: the probe's `Router` (its base, its uprights and foot brackets, the controller's tray and board), with:
  - the feet: rated ones, chosen by the machine's mass as `feet_ok` reads it (`aicad measure parts/router.py "mass()"` first; for about 45kg on six feet, `Foot("NEWPORT_M_SA2_FT_70")`, 8 to 12kg each, its M6 stud into an M6 tap in the base);
  - its checks:

```python
    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield mech.turns(self, [x, y, z], allow=[(self.x.cutter, self.y.spoil, 2 * mm)])  # into the spoilboard
        yield mech.covers(self.x.cutter.tip, self.y.spoil.top, by=[x, y])  # the 300 x 300 area (the board: 340)
        yield feet_ok(self)
        # the gantry, the brackets, the tray and the board, every screw fitted and reached (the probe's list)
        ...
```

    `covers`' area is the spoilboard's top if it is 300 x 300 inside its margin; else two corners, `(xyz(x=-150*mm, y=-150*mm, z=<its top>), xyz(x=150*mm, y=150*mm, z=<its top>))` with `on=self.y.spoil` (a corner area moves with the board).
  - Every bought part's screws `screw_fits` and `reach` (the stage's and the router's: rails, carriages, nut, BK10, BF10, motor, coupler, board, feet).

- [ ] **Step 5: Build it, check it, adjust.** `uv run aicad build examples/router/parts/router.py`; then `uv run aicad test examples/router`. Every check passes and the build reports no warning but the allowed (none is expected: a `stall-thrust` warning means a motor over 1.27N·m on the BK10, a `backdrives` one a Z without its counterbalance). Note its cold build time in the commit message (the probe's took 45 to 60s).

- [ ] **Step 6: The test.** `tests/test_router.py`:

```python
"""examples/router (R1 spec §5): one ball-screw Stage class placed three times, Z nested in X, built once for every
check of this file (a cold build is about a minute)."""
import json
import shutil
from pathlib import Path

import pytest

from aicad import build_file

ROUTER = Path(__file__).parent.parent / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(scope="module")
def router(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    return build_file("parts/router.py", root=root)


def _checks(result, start):
    return [c for c in result.checks if c.name.startswith(start)]


def test_it_builds_clean(router):
    assert router.ok and not [d for d in router.diagnostics if d.level in ("error", "warning")], \
        [d.message for d in router.diagnostics if d.level != "info"]
    assert all(c.passed for c in router.checks), [c.message for c in router.checks if not c.passed]


def test_three_axes_sweep_with_the_cutter_allowed_into_the_spoilboard(router):
    [c] = [c for c in router.checks if c.path == "router" and c.name.startswith("turns(")]
    assert "over x.plate, y.plate and x.z.plate" in c.message or "over " in c.message, c.message
    assert "may enter y.spoil up to 2mm (allow=)" in c.message, c.message


def test_the_tip_covers_the_working_area(router):
    [c] = _checks(router, "covers")
    assert "reaches all of" in c.message and "300mm x 300mm" in c.message, c.message


def test_each_axis_is_driven_with_its_stated_cut_and_z_is_held(router):
    drives = _checks(router, "drives(")
    assert len(drives) == 12  # three axes, four results each
    assert all("of external force along it" in c.message for c in drives if c.name.endswith("(motor)"))
    [hold] = [c for c in drives if c.path.endswith(".z") and c.name.endswith(": holding")]
    assert hold.warns is None and "counterbalance" in hold.message, hold.message


def test_every_bought_parts_screws_fit_and_are_reached(router):
    fits, reaches = _checks(router, "screw_fits"), _checks(router, "reach")
    assert len(fits) >= 24 and len(reaches) >= 21, (len(fits), len(reaches))


def test_the_feet_carry_the_machine(router):
    [c] = _checks(router, "feet_ok")
    assert c.passed and c.warns is None and "within" in c.message, c.message
```

  Fix the counts and the words to what the built router reads (they are the design's, not aicad's: write them from its output, once every check passes).

- [ ] **Step 7: The registry pins.** `tests/test_m2c_examples.py`: `PROJECTS` gains `"router"` (`# R1 Task 11: the router`); `test_the_examples_are_exactly_these`' set gains `"router"` (same comment).

- [ ] **Step 8: Run the tests.**

Run: `uv run pytest tests/test_router.py tests/test_m2c_examples.py -q`
Expected: PASS.

- [ ] **Step 9: Commit.**

```bash
git add examples/router tests/test_router.py tests/test_m2c_examples.py
git commit -m "R1 Task 11: examples/router, a desktop router from one ball-screw stage placed three times

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 12: Help, skills, README and discovery (model: sonnet)

**Files:**
- Create: `src/aicad/parts/help.py` (`screws_text`, `cutting_text`).
- Modify: `src/aicad/help_pages.py` (`TOPICS`: `screws` and `cutting` after `belts`), `src/aicad/mcp_server.py` (`SCREWS_URI`, `CUTTING_URI`, their resources, two lines of `INSTRUCTIONS`), `src/aicad/cli.py` (the help line's topics).
- Modify: `src/aicad/skills/building-mechanisms/SKILL.md` (its description, three Check items' clauses, a router step, two Decide-first rows, a Sounds-like row, its Resources), `src/aicad/skills/building-mechanisms/resources/decisions.md` ("A router's ball-screw axis"), `src/aicad/skills/machining-parts/SKILL.md` (a Resources line), `tests/skills/recipes.py` (the R1 recipe), `README.md` ("Ball screws and a router"; the router in "The examples").
- Create: `tests/test_r1_discovery.py`, `tests/skills/test_r1_recipes.py`.
- Run also: `tests/test_help_discovery.py`, `tests/test_mcp.py`, `tests/test_cli.py`, `tests/test_skills.py`, `tests/skills/test_a1_recipes.py`, `tests/skills/test_d1_recipes.py`, `tests/skills/test_g2b_recipes.py`, `tests/skills/test_e1_recipes.py`, `tests/test_m2c_examples.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* everything of Tasks 1 to 11 (the help's numbers are the code's: the test holds them to it).
- *Produces:* `aicad help screws`, `aicad help cutting` (and `aicad://reference/screws`, `/cutting`); the skill's router step and recipe; the README's section.

Decision 36 holds the why.

- [ ] **Step 1: Write the failing tests.** `tests/test_r1_discovery.py`:

```python
"""R1's discovery (spec §5): `aicad help screws` and `aicad help cutting`, their numbers the code's; the catalog finds
the new kinds by the words an agent uses; the skills and the README point to them and to examples/router."""
import contextlib
import io

from pathlib import Path

import pytest

from aicad.cli import main
from aicad.help_pages import TOPICS, api_text, topic_text
from aicad.parts import screw_data as sd, tool_data as td

README = Path(__file__).parent.parent / "README.md"


def _cli(*argv) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert main(list(argv)) == 0
    return out.getvalue()


def test_the_topics_are_listed():
    names = [name for name, _, _ in TOPICS]
    assert "screws" in names and "cutting" in names
    assert names.index("screws") == names.index("belts") + 1  # the drives together


def test_help_screws_holds_the_codes_numbers():
    text = " ".join(line.strip() for line in topic_text("screws").splitlines())
    assert f"{sd.critical_speed(sd.SFU1204.root.value, 450, 'fixed-supported'):,.0f}rpm" in text  # 7,302rpm
    assert f"{sd.dn_speed(sd.SFU1204.pitch_d.value):,.0f}rpm" in text  # 4,082rpm
    assert f"up to {sd.SFU1204.play} of play" in text and "supply=48" in text and "counter=" in text
    for word in ("mech.BallScrewPair", "stall-thrust", "backdrives", "EndSupport(\"BK10\")", "kind=\"slit\"",
                 "Nema(23, model=\"23HS22-2804S\")", "flange holes take M4"):
        assert word in text, word


def test_help_cutting_holds_the_codes_numbers():
    text = " ".join(line.strip() for line in topic_text("cutting").splitlines())
    assert f"{td.stickout(td.C3D_201, td.ER11).value:g}mm for a #201 in an ER11" in text  # 45.5mm
    assert "10N finishing, 25 to 30N wood roughing with 1/4in tools, 50N aggressive" in text
    for word in ("cutting_force(", "allow=[(self.cutter, self.spoilboard, 2*mm)]", "mech.covers(", "chains=",
                 "feet_ok(self)", "nose=45*mm", "measure yours", "out/machine/"):
        assert word in text, word


@pytest.mark.parametrize("query, finds", [
    ("ball screw", "SFU1204"), ("bk10", "BK10"), ("spindle", "DC52_500W"), ("end mill", "C3D_201"),
    ("collet", "ER11"), ("extrusion", "HFS5-2020"), ("t-nut", "HNTT5-5"), ("bracket", "HBLFSN5"),
    ("drag chain", "IGUS_08_20_R38"), ("sorbothane", "SORBOTHANE_150_70"), ("coupling", "COUPLER_SLIT_25_6_35X8"),
    ("nema 23", "NEMA23 23HS22-2804S"),
])
def test_the_catalog_finds_the_new_parts(query, finds):
    assert finds in _cli("catalog", query)


def test_the_api_lists_the_new_names():
    text = api_text()
    assert "feet_ok" in text and "W" in text.split("units: ")[1].split("\n")[0]
    for name in ("BallScrew", "EndSupport", "Spindle", "EndMill", "Extrusion", "DragChain", "cutting_force"):
        assert name in text, name


def test_the_skills_and_the_readme_point_to_them():
    mech = _cli("skill", "building-mechanisms")
    for word in ("mech.BallScrewPair", "aicad help cutting", "aicad help screws", "examples/router", "supply=48",
                 "allow=[(cutter, spoilboard, 2*mm)]"):
        assert word in mech, word
    assert "examples/router" in _cli("skill", "machining-parts")
    readme = README.read_text(encoding="utf-8")
    assert "## Ball screws and a router" in readme and "](examples/router/)" in readme
    assert "`aicad help screws` and `aicad help cutting`" in readme
```

  `tests/skills/test_r1_recipes.py`:

```python
"""The R1 recipe (spec §5): a router's ball-screw axis is in building-mechanisms' resources, builds clean (its drive's
four results and its stroke pass) and each of its code lines is in tests/skills/recipes.py."""
import inspect
import re

from aicad import build, skills
from aicad.profile import Profile
from tests.skills import recipes

HEADING = "## A router's ball-screw axis"


def test_the_recipe_is_in_the_skill():
    text = skills.resource_text("building-mechanisms", "decisions.md")
    assert HEADING in text and "pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), " \
                                "coupler=self.coupler)" in text


def test_it_builds_clean():
    result = build(recipes.BallScrewAxis(), Profile(process="cnc"))
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]
    drives = [c.name for c in result.checks if c.name.startswith("drives")]
    assert drives == ["drives(motor)", "drives(motor): speed", "drives(motor): thrust", "drives(motor): holding"]


def test_each_code_line_is_a_recipe_line():
    text = skills.resource_text("building-mechanisms", "decisions.md")
    text = text[text.index(HEADING):]
    text = text[:text.index("\n## ", 1)] if "\n## " in text[1:] else text
    lines = [line.strip() for line in text.splitlines()
             if re.match(r"\s{4,}\S", line) and not line.strip().startswith("-")]
    source = inspect.getsource(recipes)
    missing = [line for line in lines if line not in source]
    assert lines and not missing, missing
```

- [ ] **Step 2: Run them, see them fail.**

Run: `uv run pytest tests/test_r1_discovery.py tests/skills/test_r1_recipes.py -q`
Expected: FAIL (`"screws" in names` is false; `recipes` has no `BallScrewAxis`).

- [ ] **Step 3: The pages.** `src/aicad/parts/help.py`:

```python
"""`aicad help screws` and `aicad help cutting` (R1 spec §5): a ball-screw drive's parts and checks, and the tool tip,
the cut and the travel a router's checks read. The numbers in the text are the parts' and the checks' own, each with
its source (`tests/test_r1_discovery.py` builds the snippets and holds the numbers to the code). Pure Python."""

_SCREWS = (
    "aicad screws: ball and lead screw drives (aicad.parts, aicad.kits.mech)",
    "",
    "The parts (each sourced: aicad catalog sfu1204, aicad catalog bk10)",
    "  BallScrew(\"SFU1204\", length=450*mm): a rolled SFU (SFU1204, SFU1605, SFU1610, SFU2005; Hiwin's pitch and root",
    "    diameters, the lower published rating), along +z from its floating end's tip; its ends machined for the",
    "    support units it names (BK10/BF10 on a 1204; journal=36*mm for a TBI or Hiwin clone's BK10).",
    "    Ports bottom, float_shoulder, shoulder, motor_tip, centre.",
    "  BallNut(\"SFU1204\"): DIN 69051 form B, six holes for its screw (Ø4.5: M4 on a 1204); port flange (under the",
    "    plate: joint(self.plate.flange_seat, self.nut.flange)), Holes holes.",
    "  EndSupport(\"BK10\"), (\"BF10\"), FK and FF: THK's units, the bore along +y at centre_h (22mm), counterbored holes for",
    "    M6 (hole.clearance(M6, d=6.6*mm, cbore=(10.8*mm, 5*mm))); ports base, axis, shoulder, Holes holes.",
    "    joint(self.bk.shoulder, self.screw.shoulder) and joint(self.screw.float_shoulder, self.bf.shoulder).",
    "  Coupler(6.35*mm, 8*mm, kind=\"slit\"): Misumi's clamping slit (or \"oldham\", \"jaw\"), its rated torque and",
    "    stiffness; the 25mm class (2N·m) unless od=20*mm. A hobby helical coupler is rated 1N·m (typical): under a",
    "    NEMA 23's holding torque.",
    "  Nema(23, model=\"23HS22-2804S\"): NEMA 23 by model (23HS22-2804S, 23HS30-2804S, PKP268D28AA, PKP268D28M-L with",
    "    its brake, M-2222-3.0, M-2231-3.0), pull-out curves at 24, 45 and 75V (Novanta's, ±10%); its flange holes",
    "    take M4 (Ø5.0 ±0.25 clears no M5). Nema(..., brake=1.5*N*m) a brake from your datasheet.",
    "",
    "The drive",
    "  pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)",
    "  yield mech.drives(self.motor, slide, via=pair, accel=1000*mm/s**2, speed=100*mm/s, supply=48, force=30*N)",
    "  It gives four results: drives(motor) (the torque: the pull-out at the highest curve at or under the supply,",
    "  48V reading 45V's; past 1200rpm as 1/speed to 2400rpm), and drives(motor): speed, : thrust, : holding.",
    "  supply=48: the driver's supply in volts, a plain number. A NEMA 23 needs it; a NEMA 17's curves are 24V.",
    "  force=: an external force on the slide, a force (all of it along the slide) or a Load (its component along it):",
    "    the cut you design to (aicad help cutting). counter=: a counterbalance's lift along the slide (a gas strut).",
    "  speed: the screw's rpm against its critical speed (THK eq. 7, 0.8 in it, the supports' end fixity: BK fixed, BF",
    "    supported; over the span between them) and the DN limit of a rolled screw (TBI: Dm·n ≤ 50,000): an SFU1204",
    "    over 450mm fixed-supported 7,302rpm, its DN limit 4,082rpm. Over either fails.",
    "  thrust: the peak thrust against buckling (THK eq. 5, the fixed support to the farthest nut position) and the",
    "    root's yield: over fails; a stalled motor's thrust (2π·T·η1/l) against the fixed support's axial rating and",
    "    its holding torque against the coupler's rating warns stall-thrust (2.26N·m into a BK10: 3.2kN, over its",
    "    3.1kN: a driver current limit, a smaller motor, a larger unit).",
    "  holding: an axis off level falls when unpowered unless a brake of at least twice the back-driving torque, a",
    "    counterbalance of at least its weight, or a self-locking lead screw holds it; else it warns backdrives (a",
    "    ball screw back-drives: η2 0.90 on a 1204; 3.5kg on it, about 20mN·m).",
    "  accuracy is reported, not checked: up to 0.05mm of play in a rolled 1204's nut and ±50µm per 300mm of lead",
    "    error (C7): firmware removes the play, not the lead error.",
    "  A lead screw (mech.LeadScrewPair(..., supports=, coupler=)) gives the same four; its supports are optional.",
)

_CUTTING = (
    "aicad cutting: the tool tip, the cut, the travel and the stance of a router (aicad.parts, aicad.kits.mech)",
    "",
    "The head and the tip",
    "  Spindle(\"DC52_500W\", nose=45*mm): a 52mm DC spindle (VFD65_1500W, VFD80_2200W; the routers MAKITA_RT0701C,",
    "    DEWALT_DWP611, KRESS_800), its clamp band at z = 0, its body up, its nose down to the collet nut's face. No",
    "    maker but Kress publishes the nose: it is a parameter, measure yours. Ports clamp, nut, top.",
    "  EndMill(\"C3D_201\", collet=\"ER11\"): a cutter in its collet: its tip stands its stickout out of the nut's face",
    "    (overall length less what the collet holds: 45.5mm for a #201 in an ER11). An 8mm shank in an ER11 is refused.",
    "    joint(self.spindle.nut, self.cutter.nut); the cutter's tip port is where the cutting force acts.",
    "",
    "The cut: aicad estimates it, you state the force you design to (no default)",
    "  cut = cutting_force(\"hardwood\", EndMill(\"C3D_201\"), fz=0.05*mm, ap=3*mm, ae=6.35*mm)",
    "  F̄t = kc·ap·ae·fz·z/(π·D) (Sandvik): kc by Kienzle for aluminium_6061 (350N/mm², mc 0.25, ±35%), by unit power",
    "    for hardwood, plywood, oak and the plastics (273N/mm², ±40%; PMMA, PC assumed) and softwood, pine, MDF (91);",
    "    HDPE 150 (assumed). cut.ft, cut.feed (0.5·(π/4)·F̄t), cut.across ((π/4)·F̄t), cut.axial (0.3·F̄t); print(cut)",
    "    for the working, the source and the spread; spindle= and rpm= add its power cap, F̄t ≤ P/vc.",
    "  Design points: 10N finishing, 25 to 30N wood roughing with 1/4in tools, 50N aggressive (the R1 research).",
    "  State it where it acts: drives(..., force=30*N) on each axis, or Load(self.cutter.tip, (0*N, 30*N, 0*N)).",
    "",
    "The travel and the area",
    "  mech.turns(self, [x, y, z], allow=[(self.cutter, self.spoilboard, 2*mm)]): every pair along the motion it has",
    "    relative to the other, over the slides' box; the cutter may enter the sacrificial board up to 2mm along its",
    "    tip, any other contact is a collision (named).",
    "  mech.covers(self.cutter.tip, self.spoilboard.top, by=[x, y]): the tip reaches the whole face over the slides'",
    "    ranges, or names the shortfall on each side; a rectangle of two corners, on=self.table when it moves.",
    "  Slide(..., chains=[self.chain]): a DragChain(\"IGUS_08_20_R38\", stroke=300*mm) (L = S/2 + K, whole links) rolls",
    "    its loop at half the slide's travel in turns; place its bend at chain.bend(position) from its fixed end.",
    "",
    "The stance",
    "  Foot(\"SORBOTHANE_150_70\") (6.35 to 13.6kg each), Foot(\"NEWPORT_M_SA2_FT_70\") (8 to 12kg, an M6 stud): rated",
    "    feet. yield feet_ok(self): the machine's weight over its feet, each foot's share against its window (over",
    "    fails, under warns foot-load); a Bumpon has no rating and is refused.",
    "",
    "The frame",
    "  Extrusion(\"HFS5-2040\", length=400*mm): Misumi's T-slot, its catalog section in holds (J labelled typical),",
    "    TNut(\"HNTT5-5\") in a slot, Bracket(\"HBLFSN5\") (Misumi's 1176N allowable) in a corner.",
    "  A machined plate (process cnc) is exported for the shop: aicad export FILE --format step --each writes",
    "    out/machine/<part path>.step (the machining-parts skill).",
)


def screws_text() -> str:
    """`aicad help screws` (no trailing newline)."""
    return "\n".join(_SCREWS)


def cutting_text() -> str:
    """`aicad help cutting` (no trailing newline)."""
    return "\n".join(_CUTTING)
```

- [ ] **Step 4: The topics, the MCP, the CLI, the skills, the recipe, the README.** Apply:

```diff
--- a/src/aicad/help_pages.py
+++ b/src/aicad/help_pages.py
@@ -298,6 +298,10 @@
     ("lints", "aicad.lints:lints_text", "every lint: what it measures and its fix"),
     ("gears", "aicad.kits.mech:gears_text", "the gear kit: layers, conventions, checks and fixes"),
     ("belts", "aicad.kits.mech:belts_text", "GT2 belt drives: mech.Belt, belt_ok, hole.belt_clamp, drives, sag, lifts"),
+    ("screws", "aicad.parts.help:screws_text",
+     "ball and lead screw drives: BallScrew, BallNut, EndSupport, mech.BallScrewPair, drives' speed, thrust, holding"),
+    ("cutting", "aicad.parts.help:cutting_text",
+     "a router's tip and cut: Spindle, EndMill, cutting_force, turns(allow=), covers, chains, feet_ok, extrusions"),
     ("holes", "aicad.hole:holes_text", "the hole vocabulary: specs, the process rule, checks and refusals"),
     ("layout", "aicad.layout_help:layout_text",
      "Stack, xyz, what measures and checks take, and a part's print direction"),

--- a/src/aicad/mcp_server.py
+++ b/src/aicad/mcp_server.py
@@ -131,6 +131,7 @@
 from aicad.help_pages import addressing_text, api_text, help_index_text, materials_text, project_text
 from aicad.kits.fdm import fdm_text
 from aicad.structure import structure_text
+from aicad.parts.help import cutting_text, screws_text
 from aicad.compare import sheet_text as compare_sheet_text
 from aicad.cards import CardError
 from aicad.replies import (build_status, build_summary, card_index_text, card_text, cards_lines, catalog_text,
@@ -166,6 +167,9 @@
 mech.Planetary.options, mech.WormPair or mech.Mesh.
 For a belt drive (GT2 pulleys, an open belt clamped at a carriage, a tensioner, a plotter's axis),
 aicad://reference/belts: mech.Belt, belt_ok, hole.belt_clamp, drives, sag and lifts.
+For a ball-screw drive (an SFU on BK/BF supports, a NEMA 23 by model and supply), aicad://reference/screws:
+mech.BallScrewPair and drives' speed, thrust and holding. For a router's spindle, cutter, cut, travel and feet,
+aicad://reference/cutting: cutting_force (state the force you design to), turns(allow=), covers, feet_ok.
 For a screw, insert, shaft or panel-part hole, aicad://reference/holes is the vocabulary: hole.clearance(M3) and
 the rest.
 For heights, offsets and measures, aicad://reference/layout: Stack, xyz, measuring a feature, gap() to a datum.
@@ -765,6 +769,8 @@
 API_URI = "aicad://reference/api"  # aicad help api (D1)
 MATERIALS_URI = "aicad://reference/materials"  # aicad help materials (D1)
 BELTS_URI = "aicad://reference/belts"  # aicad help belts (G2b)
+SCREWS_URI = "aicad://reference/screws"  # aicad help screws (R1)
+CUTTING_URI = "aicad://reference/cutting"  # aicad help cutting (R1)
 FDM_URI = "aicad://reference/fdm"  # aicad help fdm (E1)
 STRUCTURE_URI = "aicad://reference/structure"  # aicad help structure (E1)
 PROJECT_URI = "aicad://reference/project"  # aicad help project
@@ -912,6 +918,12 @@
     server.resource(BELTS_URI, name="belts", mime_type="text/plain",
                     description="GT2 belt drives: mech.Belt, belt_ok and its sources, hole.belt_clamp, tensioners, "
                                 "drives, sag and lifts (the text of aicad help belts)")(belts_text)
+    server.resource(SCREWS_URI, name="screws", mime_type="text/plain",
+                    description="ball and lead screw drives: BallScrew, BallNut, EndSupport, mech.BallScrewPair, "
+                                "drives' speed, thrust and holding (the text of aicad help screws)")(screws_text)
+    server.resource(CUTTING_URI, name="cutting", mime_type="text/plain",
+                    description="a router's tip and cut: Spindle, EndMill, cutting_force, turns(allow=), covers, "
+                                "drag chains, feet_ok (the text of aicad help cutting)")(cutting_text)
     server.resource(FDM_URI, name="fdm", mime_type="text/plain",
                     description="FDM printing: print direction, fdm.split and its seams, the across-layer rule (the "
                                 "text of aicad help fdm)")(fdm_text)

--- a/src/aicad/cli.py
+++ b/src/aicad/cli.py
@@ -20,8 +20,9 @@
     aicad test    [DIR] [--checks] [--no-skills]
                                               every parts/*.py main part, a line each
     aicad help    [TOPIC]                     the topics, a line each; or a topic's page (features, frames,
-                                              lints, gears, belts, holes, layout, threads, addressing, api,
-                                              materials, fdm, structure, project): every feature and sketch
+                                              lints, gears, belts, screws, cutting, holes, layout, threads,
+                                              addressing, api, materials, fdm, structure, project): every feature
+                                              and sketch
                                               (arguments, roles, aliases, frames), how u, v and n are chosen,
                                               every lint (what it measures, its
                                               fix), the gear kit (G1, G2a), the hole vocabulary (M6a), layout
@@ -30,6 +31,7 @@
                                               how faces, patterns, points and frames are named, the exported
                                               names by area, the materials and their densities (D1), GT2 belt
                                               drives: mech.Belt, belt_ok, hole.belt_clamp, drives, sag, lifts (G2b),
+                                              ball-screw drives and a router's tip, cut, travel and feet (R1),
                                               printing (fdm.split) and frame strength (holds) (E1), every
                                               project.toml key, its default and what reads it
     aicad skill   [NAME [FILE] | NAME --example]

--- a/src/aicad/skills/building-mechanisms/SKILL.md
+++ b/src/aicad/skills/building-mechanisms/SKILL.md
@@ -1,29 +1,29 @@
 ---
 name: building-mechanisms
-description: Use when a design moves (a carriage on rods or a rail, a lead screw, a motor driving a shaft, a stage, a slide, a belt drive (GT2 pulleys, a belt clamped at a carriage, a tensioner), a servo pen lift, a plotter's axis) or takes bought-in motion parts (a stepper, a coupler, LM8UU bearings, rods, a flange nut, 608s, pulleys, idlers, a servo): place the bought-in parts from aicad.parts, declare a belt with mech.Belt and prove it with belt_ok, size the motor with drives, prove the stroke with mech.Slide or a Train, and every screw's reach.
+description: Use when a design moves (a carriage on rods or a rail, a lead or ball screw, a motor driving a shaft, a stage, a slide, a belt drive (GT2 pulleys, a belt clamped at a carriage, a tensioner), a servo pen lift, a plotter's axis, a CNC router's axes, its spindle and cutter) or takes bought-in motion parts (a stepper, a coupler, LM8UU bearings, rods, a flange nut, a ball screw and its BK/BF supports, MGN rails, 608s, pulleys, idlers, a servo, a spindle, a drag chain, rated feet): place the bought-in parts from aicad.parts, declare a belt with mech.Belt and prove it with belt_ok, size the motor with drives, prove the stroke with mech.Slide or a Train, and every screw's reach.
 ---
 
 # Building mechanisms
 
 A mechanism is mostly bought-in parts held in the right places by printed ones. Place each bought-in part as a
-part (aicad.parts: Nema, Coupler, LeadScrew, FlangeNut, Rod, LinearBearing, BallBearing, Rail, Carriage, Pulley,
-Idler, Servo, ServoHorn), never
+part (aicad.parts: Nema, Coupler, LeadScrew, FlangeNut, BallScrew, BallNut, EndSupport, Rod, LinearBearing,
+BallBearing, Rail, Carriage, Pulley, Idler, Servo, ServoHorn, Spindle, EndMill, DragChain, Extrusion, Foot), never
 from memory: its sizes are sourced, and its body lets aicad check interference and measure against it. Then prove
 the motion over its whole stroke, and that every screw can be reached once the parts are together.
 
 ## Check
 
-- [ ] bought-in: Every bought-in part is an aicad.parts part (or its spec), placed by its ports; no bought-in size is typed from memory (aicad catalog lm8uu); a typical value (a coupler, a T8 nut) is labelled so in the docstring.
+- [ ] bought-in: Every bought-in part is an aicad.parts part (or its spec), placed by its ports; no bought-in size is typed from memory (aicad catalog lm8uu); a typical value (a coupler, a T8 nut) is labelled so in the docstring; a parameter no maker publishes (a spindle's nose=) is measured, and says so.
 - [ ] guide-rods: Two parallel rods: one fixed, pressed (or clamped) at one end, its other end and the other rod in slide bores (floating), so the pair never binds; no rod pressed or clamped at both ends.
 - [ ] bearing-retention: Each LM8UU is held: a press pocket with a shoulder (hole.bore(LM8UU, fit="press", shoulder=True)), two from either end with a lip between; its under-seat check passes.
 - [ ] lead-screw: The lead screw is fixed at one end only (the motor's coupler), its other end free or in a loose guide; the nut floats or the coupler is flexible.
 - [ ] motor-mount: The motor's plate follows the nema_motor card (self.follows); its screws pass screw_fits into the motor's threads (into=self.motor.screw_holes: at most their 4.5mm); the plate is PETG or ABS, never PLA.
-- [ ] stroke: The stroke is proved over its whole range: mech.turns(self, slide), or mech.turns(self, train) with the lead screw driving the Slide (over=stroke when it drives the nut), the carried parts with it: everything that rides on the carriage (bearings, the nut, a clamped tool) is in carried=, since only the Slide's part and carried= move; range= and at= are on one scale you choose, at= where the part is built on it (not offsets from its placement); no parameter-sweep builds. Two axes of one design are one sub-assembly class exporting its motion (self.port("travel", slide)), placed twice and swept from the machine: mech.turns(self, [self.x.travel, self.y.travel]).
+- [ ] stroke: The stroke is proved over its whole range: mech.turns(self, slide), or mech.turns(self, train) with the lead screw driving the Slide (over=stroke when it drives the nut), the carried parts with it: everything that rides on the carriage (bearings, the nut, a clamped tool) is in carried=, since only the Slide's part and carried= move; range= and at= are on one scale you choose, at= where the part is built on it (not offsets from its placement); no parameter-sweep builds. Two axes of one design are one sub-assembly class exporting its motion (self.port("travel", slide)), placed twice and swept from the machine: mech.turns(self, [self.x.travel, self.y.travel]); a router's three with its cutter allowed into the spoilboard, mech.turns(self, [x, y, z], allow=[(cutter, spoilboard, 2*mm)]), and its area by mech.covers(cutter.tip, area, by=[x, y]).
 - [ ] reach: Every screw passes reach() (at the carriage's position it is driven from: at=slide.to(...)), or the docstring says why the conservative check is wrong there. A machine on feet stands on a desk: a screw driven up from under its base is blocked, unless driven at the bench (reach(..., desk=False)).
 - [ ] nut-traps: A nut is held in hole.nut_trap (screw_fits into it), its print orientation stated: a top-loaded pocket opens away from the bed, a captive one has its slot.
 - [ ] load-path: holds(...) passes on each belt loop (its towers and what joins them) and on the heaviest load path, and belt_ok's frame rule passes, with no force typed that the model has (aicad help structure); a load hangs from no screw in tension: a flange nut's flange under the carriage.
 - [ ] belt: An open belt clamped at the carriage (mech.Belt(..., ends=(clamp_a, clamp_b)), hole.belt_clamp()), its wraps from aicad.parts (Pulley, Idler, or a stack of F695s on its back), belt_ok(belt, slide=...) passing; its tensioner a Slide on its idler (tensioner=), locked by a screw (never a free spring on an axis that reverses), its range at least belt_ok's travel (2mm + stretch + installation slack); a closed loop only between shafts, its stock length reached.
-- [ ] drive-sizing: Each motor passes mech.drives(motor, train, accel=, speed=) with no inertia-ratio warning, or the docstring says why (a closed-loop driver); each guide rod passes mech.sag; no mass typed as a constant (mass(part) reads it).
+- [ ] drive-sizing: Each motor passes mech.drives(motor, train, accel=, speed=) with no inertia-ratio warning, or the docstring says why (a closed-loop driver); each guide rod passes mech.sag; no mass typed as a constant (mass(part) reads it). A NEMA 23 states its supply (supply=48); a ball screw is a mech.BallScrewPair with its supports and coupler, its speed, thrust and holding results pass with no stall-thrust or backdrives warning (a vertical axis held by a brake or counter=); a cutting force is stated (force=), from cutting_force, never assumed.
 - [ ] pen-lift: A servo lifts the pen and gravity lowers it: mech.Swing on the horn plus mech.Follower on the sleeve, turns over the swing (the lift's travel in its message), mech.lifts passing with no servo-preload warning.
 
 ## Steps
@@ -41,7 +41,11 @@
 5. A machine of repeated axes: build the axis once as an Assembly in its own frame, exporting its travel, belt,
    carriage and the parts the machine checks (self.port(...)); place it twice; check what meets both axes from the
    machine (resources/decisions.md, "Two axes from one sub-assembly"; examples/plotter).
-6. Answer each Check item in the docstring; resources/decisions.md has the recipes, numbers.md the sizes.
+6. A router: one ball-screw stage class placed three times (Z on X's plate), the spindle clamped by its band, the
+   cutter in its collet (its tip from the stickout), a drag chain on the moving axis, rated feet (feet_ok); state
+   the cut (aicad help cutting) and drive each axis with it (aicad help screws; resources/decisions.md, "A router's
+   ball-screw axis"; examples/router).
+7. Answer each Check item in the docstring; resources/decisions.md has the recipes, numbers.md the sizes.
 
 ## Decide first
 
@@ -50,6 +54,8 @@
 | a carriage on two rods | `Rod` x 2, `LinearBearing("LM8UU")` in shouldered press pockets, `mech.Slide(carriage, along=, range=)` |
 | a carriage on a rail | `Rail("MGN12", length)`, `Carriage("MGN12H")` on its `rail` port, `mech.Slide` |
 | a stepper lifting a carriage | `Nema(17)` on a card-made plate, `Coupler`, `LeadScrew("Tr8x2")`, `FlangeNut("T8")` under the carriage, a `mech.Train` of a `mech.LeadScrewPair` |
+| a ball-screw axis | `BallScrew("SFU1204", 450*mm)` on `EndSupport("BK10")` and `("BF10")`, `BallNut` under the plate, `Coupler(..., kind="slit")`, `Nema(23, model=...)`, `mech.BallScrewPair(..., supports=, coupler=)` |
+| a spindle and its cutter | `Spindle("DC52_500W", nose=...)` clamped by its band, `EndMill("C3D_201", collet="ERM11")`, `joint(spindle.nut, cutter.nut)` |
 | a shaft in two bearings | `BallBearing("608")` x 2 in `hole.bore(..., fit="press", shoulder=True)`, the spacer a `Stack` (fitting-parts) |
 | a nut held in a printed part | `hole.nut_trap(M3)`, `screw_fits(..., into=<the trap>)` |
 | a belt axis | `Pulley(20)` on the motor, `Idler(20)`, `mech.Belt([...], ends=...)`, `hole.belt_clamp()` on the carriage |
@@ -63,6 +69,7 @@
 | "a focus stage", "a Z axis" | a lead-screw Train, turns over the stroke |
 | "can I get a key on that screw?" | reach() on every screw, at the carriage's position |
 | "a plotter", "a pen plotter", "a CNC axis" | one belt axis class placed twice, turns(self, [self.x.travel, self.y.travel]) |
+| "a CNC router", "a mill" | one ball-screw stage placed three times, turns(..., allow=), covers, drives with a stated cut |
 | "GT2", "a timing belt" | mech.Belt and belt_ok (aicad help belts) |
 
 More in `resources/sounds-like.md`.
@@ -91,4 +98,7 @@
 - `examples/plotter` (in aicad's repository): the whole pen plotter, one belt axis class placed twice (the bed's
   turned 90deg), a printed base split in four tiles on feet.
 - `aicad help belts`: the belt's declaration, its rules and their sources, drives, sag and lifts.
+- `aicad help screws`: a ball-screw drive's parts and drives' speed, thrust and holding; `aicad help cutting`: the
+  tip, the cut, turns(allow=), covers, drag chains, feet_ok.
+- `examples/router` (in aicad's repository): a desktop router, one ball-screw stage placed three times.
 

--- a/src/aicad/skills/building-mechanisms/resources/decisions.md
+++ b/src/aicad/skills/building-mechanisms/resources/decisions.md
@@ -335,3 +335,32 @@
 never `self.gantry.head.pen`). drives, sag, lifts and belt_ok are measured inside the lowest sub-assembly holding the
 part and the motion, so a turned axis reads as it does alone. examples/plotter is the whole machine.
 
+## A router's ball-screw axis
+A router's axis is bought parts on a machined bed: an SFU1204 between a BK10 (fixed, at the motor) and a BF10, its
+nut under the table, the table on four MGN12H, a NEMA 23 through a slit coupler (the 25mm class, 2N·m: a hobby
+helical coupler's 1N·m is under a NEMA 23's holding torque). Joint the screw to its supports by their shoulders and
+the coupler to the screw's motor journal:
+
+        self.bk = EndSupport("BK10").at(200 * mm, 0 * mm, 0 * mm, turn=-90 * deg)
+        self.screw = BallScrew("SFU1204", 450 * mm)
+        joint(self.bk.shoulder, self.screw.shoulder)
+        self.bf = EndSupport("BF10")
+        joint(self.screw.float_shoulder, self.bf.shoulder)
+        self.motor = Nema(23, model="23HS22-2804S").at(260 * mm, 0 * mm, 22 * mm, axis="-x")
+        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
+        joint(self.screw.motor_tip, self.coupler.seat_b)
+
+and drive it as a ball screw, its supports and coupler named, at its driver's supply, with the cut stated:
+
+        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
+        yield mech.drives(self.motor, slide, via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48,
+                          force=30 * N)
+
+drives gives four results: the torque (its accuracy reported), the speed (critical speed, the DN limit), the thrust
+(buckling; a stalled motor into the BK10 and through the coupler) and the holding. On a vertical axis add a brake
+(`Nema(23, model="PKP268D28M-L")`, or `brake=`) or a counterbalance (`counter=`); a 2.26N·m motor stalled on a 1204
+pushes 3.2kN into a BK10 rated 3.1kN, so a driver current limit, or a 1.2N·m motor. The machine sweeps its three
+axes with the cutter allowed into the spoilboard and checks the area: `aicad help cutting`. examples/router is a
+whole router built from this axis.
+
+

--- a/src/aicad/skills/machining-parts/SKILL.md
+++ b/src/aicad/skills/machining-parts/SKILL.md
@@ -105,5 +105,7 @@
 - `resources/numbers.md`: the rules of thumb, with sources.
 - `resources/sounds-like.md`: a user's words, and the machining rule they mean.
 - `example/`: an aluminium adapter plate, one setup: a recess, tapped and counterbored holes, the machined `[fits]`.
+- `examples/router` (in aicad's repository): a router's 6061 plates, each exported for the shop to
+  `out/machine/<part path>.step` (step 7).
 - `working-to-a-standard` (listed once a part follows a spec card or names one; otherwise read it by name): a part made to a published standard.
 

--- a/tests/skills/recipes.py
+++ b/tests/skills/recipes.py
@@ -1,12 +1,14 @@
 """The D1 recipes (spec §6), each as the skills' resources write it, built by tests/skills/test_d1_recipes.py; the G2b
 recipes after them (G2b spec §6), built by tests/skills/test_g2b_recipes.py; the E1 recipe (E1 spec §7), built by
-tests/skills/test_e1_recipes.py; the A1 recipe last (A1 spec §7), built by tests/skills/test_a1_recipes.py."""
-from aicad import (M3, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Pose, Sketch, Stack, check, deg,
-                   hole, holds, joint, min_wall, mm, reach, s, screw_fits, xyz)
+tests/skills/test_e1_recipes.py; the A1 recipe (A1 spec §7), built by tests/skills/test_a1_recipes.py; the R1 recipe
+last (R1 spec §5), built by tests/skills/test_r1_recipes.py."""
+from aicad import (M3, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, N, Part, Pose, Sketch, Stack, check,
+                   deg, hole, holds, joint, min_wall, mm, reach, s, screw_fits, xyz)
 from aicad.cards import nema_motor
 from aicad.hole import clamp_pitch_offset
 from aicad.kits import mech
-from aicad.parts import B608, LM8UU, Coupler, Idler, LeadScrew, Nema, Pulley, Rod, Servo, ServoHorn
+from aicad.parts import (B608, LM8UU, BallNut, BallScrew, Carriage, Coupler, EndSupport, Idler, LeadScrew, Nema, Pulley,
+                         Rail, Rod, Servo, ServoHorn)
 
 MOTOR = nema_motor.face(17)
 
@@ -371,3 +373,55 @@
         yield mech.turns(self, [self.x.travel, self.y.travel])
         yield from mech.belt_ok(self.y.belt, slide=self.y.travel)
 
+
+# --- R1 (spec §5): a router's ball-screw axis, built by tests/skills/test_r1_recipes.py ------------------------------
+class AxisBed(Part):
+    """The axis' bed: a 500 x 120 x 10 6061 plate under the rails and the supports."""
+
+    process = "cnc"
+    material = "aluminium_6061"
+
+    def build(self):
+        self.slab = Box(500 * mm, 120 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
+
+
+class AxisTable(Part):
+    """The moving table, 150 x 120 x 12 6061, on four MGN12H; the cut acts at its top."""
+
+    process = "cnc"
+    material = "aluminium_6061"
+
+    def build(self):
+        self.slab = Box(150 * mm, 120 * mm, 12 * mm)
+        self.port("top", self.slab.top)
+
+
+class BallScrewAxis(Assembly):
+    """An SFU1204 on a BK10 and a BF10, its nut under a table on four MGN12H, a 56mm stepper (23HS22-2804S) at 48V
+    through a slit coupler. (Its docstring names no motor standard: the card lint reads this module's text, and the
+    D1 recipes beside it must not be told to follow a card.)"""
+
+    def build(self):
+        self.bed = AxisBed()
+        self.bk = EndSupport("BK10").at(200 * mm, 0 * mm, 0 * mm, turn=-90 * deg)
+        self.screw = BallScrew("SFU1204", 450 * mm)
+        joint(self.bk.shoulder, self.screw.shoulder)
+        self.bf = EndSupport("BF10")
+        joint(self.screw.float_shoulder, self.bf.shoulder)
+        self.nut = BallNut("SFU1204").at(0 * mm, 0 * mm, 22 * mm, axis="+x")
+        self.table = AxisTable().at(0 * mm, 0 * mm, 45 * mm)
+        self.rails = Rail("MGN12", 450 * mm).at_each([Pose(-225 * mm, y, 0 * mm) for y in (-50 * mm, 50 * mm)])
+        self.carriages = Carriage("MGN12H").at_each([Pose(x, y, 0 * mm) for x in (-40 * mm, 40 * mm)
+                                                     for y in (-50 * mm, 50 * mm)])
+        self.motor = Nema(23, model="23HS22-2804S").at(260 * mm, 0 * mm, 22 * mm, axis="-x")
+        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
+        joint(self.screw.motor_tip, self.coupler.seat_b)
+
+    def checks(self):
+        slide = mech.Slide(self.table, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm,
+                           carried=[self.nut, self.carriages], rides=[self.rails, self.screw])
+        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
+        yield mech.drives(self.motor, slide, via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48,
+                          force=30 * N)
+        yield mech.turns(self, slide)
+

--- a/README.md
+++ b/README.md
@@ -141,6 +141,7 @@
 - [examples/stage/](examples/stage/): a motorised focus stage for a USB microscope, printed in PETG (D1). Every bought-in part is an `aicad.parts` part: a NEMA 17 on a plate made to the `nema_motor` card, a helical coupler, a Tr8x2 lead screw fixed at the coupler only, its T8 nut's flange under the carriage, two 8mm rods (one pressed, one sliding) and four LM8UU pressed against lips (`hole.bore(LM8UU, fit="press", shoulder=True)`); the frame screws down to a base plate's nut traps (`hole.nut_trap(M3)`). `mech.turns(self, train)`, the screw driving a `mech.Slide`, proves the 70mm stroke, `screw_fits` every screw's length and `reach` the key of every screw driven in place (the frame's, the plate's, the coupler's set screws and the motor's, these with the carriage lowered, `at=slide.to(0*mm)`: raised, the carriage blocks them); the T8 nut's four M3 are driven at the bench, before the lead screw goes through it. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
 - [examples/plotter_axis/](examples/plotter_axis/): one X axis of a pen plotter, printed in PETG and ASA (G2b). A NEMA 17 under a bridge made to the `nema_motor` card drives an open GT2 belt (`mech.Belt`) over a 20T pulley and a 20T idler, its two ends pressed into printed tooth clamps (`hole.belt_clamp()`) on a carriage that runs on two 8mm rods and four LM8UU; the idler rides a slider locked by an M3 pull screw into a captive nut, the belt's tensioner. An SG90 on the carriage lifts the pen: a `mech.Swing` on its horn and a `mech.Follower` on the pen's sleeve, gravity lowering it. `mech.belt_ok` (its frame rule too), `mech.drives`, `mech.sag`, `mech.lifts` and `mech.turns` (the band re-solved at every step) pass, `holds` on its belt loop (the rods bearing on the motor's bridge and the idler's mount, both screwed down to the board, their screws rated as the board's support), and every screw's length and reach. `-o travel=60mm` moves the carriage (-60 to 60mm), `-o lift=30deg` lifts the pen. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
 - [examples/plotter/](examples/plotter/): an A6 pen plotter printed in PETG (A1), the first whole machine. One `BeltAxis` sub-assembly (a NEMA 17 driving a GT2 belt round an idler on a tensioner, a carriage on two rods and four LM8UU) placed twice, the bed's turned 90deg, each exporting its travel, belt, carriage and the parts the machine checks; an SG90 pen lift on X's carriage; a printed base split in four tiles (`fdm.split`) on rubber feet. `mech.turns` over both axes' rectangle and over the pen lift, `belt_ok` on both belts, `drives`, `holds` on both belt loops and on the bed's weight through its bearings (sliding joints), and every screw's `reach` on the desk pass. Follows `building-mechanisms`, `designing-for-fdm` and `fitting-parts`.
+- [examples/router/](examples/router/): a desktop CNC router of 6061 plates (R1), 300 x 300 x 80mm. One ball-screw `Stage` (an SFU1204 on a BK10 and a BF10, MGN12H blocks, a NEMA 23 at 48V through a slit coupler) placed three times, Z on X's plate; a 52mm ER11 spindle and a 1/4in cutter, an MDF spoilboard, a drag chain on X, rated feet. `mech.turns` over the three axes with the cutter allowed into the spoilboard, `covers` on the 300 x 300 area, `drives` on each axis with a stated cut and Z held by its counterbalance, every bought part's screws fitted and reached, and `feet_ok` pass. Follows `building-mechanisms` and `machining-parts`.
 
 Each skill's example builds a piece of its own, none of them one of these (`aicad skill NAME --example`): a lead-screw stand (`building-mechanisms`), a printed wall hook (`designing-an-object`), a pine drawer (`making-joints`), a headphone hanger (`mounting-and-bracing`), a flange block for a 608 bearing (`fitting-parts`), a sensor box with a USB-C socket (`housing-electronics`), a phone stand printed on its side (`designing-for-fdm`), an aluminium adapter plate (`machining-parts`) and a plate for a NEMA 17 stepper (`working-to-a-standard`). [renders](docs/images/m2d/skills/)
 
@@ -620,6 +621,39 @@
 
 [examples/plotter_axis/](examples/plotter_axis/) is one X axis of a pen plotter: this belt on a NEMA 17, the carriage on two rods and four LM8UU, an idler tensioner locked by a pull screw, and an SG90 pen lift on the carriage, with `belt_ok` (its frame rule too), `drives`, `sag`, `lifts` and `turns` passing, and `holds` on its belt loop.
 
+## Ball screws and a router
+
+A router's axes are ball screws, rails and a spindle, all bought: `aicad catalog sfu1204`, `aicad catalog bk10`, `aicad catalog spindle`, `aicad catalog extrusion`, each value with its source, the conservative one where makers disagree, a parameter where none publishes one (a spindle's nose, `Spindle("DC52_500W", nose=45*mm)`: measure yours). Every bought part's holes name their screw (a NEMA 23's Ø5.0 takes an M4, a BK10's Ø6.6 under its Ø10.8 counterbore an M6), so `screw_fits` and `reach` read them. `mech.BallScrewPair(screw, nut, supports=(bk, bf), coupler=)` drives a slide as a lead screw does, and `drives` on it gives four results: the torque at the driver's supply (`supply=48`: Novanta's NEMA 23 curves at 24, 45 and 75V) with the cut you state (`force=`), the screw's critical speed and DN limit, its buckling and the thrust a stalled motor pushes into the BK10, and whether an axis off level falls when unpowered (a brake or `counter=`). aicad estimates the cut, `cutting_force(material, cutter, fz=, ap=, ae=)`, and prints its coefficient's source and spread; you state the force you design to. `mech.turns(self, [x, y, z], allow=[(cutter, spoilboard, 2*mm)])` sweeps the three axes with the cutter allowed into the spoilboard, `mech.covers(cutter.tip, area, by=[x, y])` checks the working area, a `DragChain` on a slide rolls at half its travel, and `feet_ok(self)` puts the machine's weight on rated feet. `aicad help screws` and `aicad help cutting` have the rules.
+
+```python fragment
+from aicad import Assembly, N, joint, mm, s
+from aicad.kits import mech
+from aicad.parts import BallNut, BallScrew, Coupler, EndSupport, Nema
+
+
+class Axis(Assembly):
+    def build(self):
+        ...  # the bed, the rails and carriages, the table (6061 plates of your own)
+        self.bk = EndSupport("BK10")
+        self.screw = BallScrew("SFU1204", 450*mm)
+        joint(self.bk.shoulder, self.screw.shoulder)
+        self.bf = EndSupport("BF10")
+        joint(self.screw.float_shoulder, self.bf.shoulder)
+        self.nut = BallNut("SFU1204")
+        joint(self.table.nut_seat, self.nut.flange)
+        self.coupler = Coupler(6.35*mm, 8*mm, kind="slit")
+        joint(self.screw.motor_tip, self.coupler.seat_b)
+        self.motor = Nema(23, model="23HS22-2804S")
+        joint(self.coupler.seat_a, self.motor.shaft_tip)
+
+    def checks(self):
+        slide = mech.Slide(self.table, along="+x", range=(-150*mm, 150*mm), at=0*mm, carried=[self.nut])
+        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
+        yield mech.drives(self.motor, slide, via=pair, accel=1000*mm/s**2, speed=100*mm/s, supply=48, force=30*N)
+```
+
+[examples/router/](examples/router/) is a whole desktop router built from one such axis placed three times.
+
 ## Frame strength
 
 A printed machine holds its loads or folds; `holds(*path, loads=..., supports=..., deflection=...)` checks which, as a frame of beams (not FEA). The path is the parts the load runs through (a motor's tower, the base, the idler's mount; a part pattern; an `fdm.split`); the loads come from the model (each `mech.Belt`'s tension, the parts' weight, each `mech.drives` check's peak) plus your own `Load(port, force, kind="short")`; the supports are the feet under the path (else the parts off it that hold it), or `Support(...)`. Each part is sliced into beams from its real solid (walls and infill counted), the joints found (screws through a contact patch, contacts, press fits), and each case solved twice, its joints rigid and pinned. Each member's stress is judged against its material's allowable along or across its print direction (`aicad help materials` has the printed strengths and their sources), each screw against its pull-out, bearing and slip, and each answer says where the beam model stops ("not a beam: needs FEA", "folds"). `screw_fits(..., load=)` rates a screw group the same way; `mech.belt_ok`'s frame rule says what tension a belt's tensioner can reach on its frame. `fdm.split(part, at=[xyz(x=0*mm)])` cuts a part larger than the bed into half-lapped pieces whose seams `holds` checks. A rod in a slide bore, or an LM8UU on its rod, is a sliding joint: it carries load across the rod and none along it, so a carriage's weight reaches its end blocks and its base (`holds(self.carriage, self.rods, self.left_end, self.right_end, self.base, loads="weight")`); along the rods the belt holds it (`loads=self.belt`). In a machine of sub-assemblies `holds` takes a child's exported parts (or the whole child) on its path and in `supports=`, and its exported belt in `loads=`. `aicad help structure` and `aicad help fdm` have the rules and a worked example.
```

  `building-mechanisms/SKILL.md` stays at 103 lines and 12 Check items (the cap: no new item, three items gain a clause). The recipe's docstring names no motor standard on purpose: the `card-available` lint reads `recipes.py`'s text, and a "NEMA 23" there told the D1 recipes beside it to follow the card (`tests/skills/test_d1_recipes.py`). Write the README's router item from the router Task 11 built (its parts and its passing checks); the text above is the prototype's, before the example existed.

- [ ] **Step 5: Run the tests.**

Run: `uv run pytest tests/test_r1_discovery.py tests/skills/test_r1_recipes.py tests/test_help_discovery.py tests/test_mcp.py tests/test_cli.py tests/test_skills.py tests/skills/test_a1_recipes.py tests/skills/test_d1_recipes.py tests/skills/test_g2b_recipes.py tests/skills/test_e1_recipes.py tests/test_m2c_examples.py tests/test_meta.py -q`
Expected: PASS.

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/parts/help.py src/aicad/help_pages.py src/aicad/mcp_server.py src/aicad/cli.py \
  src/aicad/skills/building-mechanisms/SKILL.md src/aicad/skills/building-mechanisms/resources/decisions.md \
  src/aicad/skills/machining-parts/SKILL.md tests/skills/recipes.py README.md tests/test_r1_discovery.py \
  tests/skills/test_r1_recipes.py
git commit -m "R1 Task 12: aicad help screws and cutting, building-mechanisms' router, its ball-screw recipe, the README

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 13: The after-probe, the comparison, the review, the suite and the close (controller-run)

**Files:**
- Create: `docs/superpowers/practice/router-probe-after/BRIEF.md`, `docs/superpowers/practice/router-probe-after/project/` (the session's work), its `REPORT.md` (the session's report, then the controller's comparison).
- Modify: the R1 spec (`docs/superpowers/specs/2026-10-12-aicad-r1-router-drives-design.md`: its status and an `## Outcome` section), `docs/superpowers/roadmap-backcast-cnc-router.md` (an R1 row after A1's done row, :918), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §10 (an R1 row after A1's, :1291; "**Milestone R1: done**" and "**Milestone R1 carry-overs:**" after A1's carry-overs, :1655).

- [ ] **Step 1: The brief.** `BRIEF.md`: `docs/superpowers/practice/router-probe/BRIEF.md` word for word, its title "Router after-probe (R1): the brief" and its working directory `docs/superpowers/practice/router-probe-after/project/`. Create `project/project.toml` with the probe's (`[project]` `process = "fdm"`, `material = "petg"`, its `[fdm]` and `[fits]`; not its `[materials.mdf]`: MDF is built in now) and an empty `project/parts/`.
- [ ] **Step 2: One session.** Dispatch one fresh agent (the router probe's model) with only the brief and the checkout at the R1 head: nothing about the spec, this plan or what changed. Its working directory is the project; it may use the CLI, `aicad help`, the skills, the catalog and the README (`examples/router` is there: say nothing of it). If writing `REPORT.md` is refused, it returns the report as text (the controller saves it verbatim, with a note). Keep its tool-call count, its commands and its build times (cold, warm). If it ends without a router that builds, record that; do not rescue it.
- [ ] **Step 3: Compare.** Append to `REPORT.md` a section "Against the router probe":
  - a table of the probe's 11 stuck points (`docs/superpowers/practice/router-probe/project/REPORT.md` §2), each gone, reduced or remaining, with the evidence; those spec §6 left out (tip deflection, rail and screw stiffness, extrusion torsion, plates, CNC lints, chatter) marked "out of scope (R2 or later)";
  - the new stuck points;
  - spec §7's after-probe criterion item by item: bought parts from the catalog with no `assumed` sizes; ball-screw drives checked with `supply=`, a stated cut, Z held; every bought part's screws in `screw_fits` and `reach`; `turns` over three axes with `allow=`; `covers`; rated feet with `feet_ok`; its tool calls against about 105; its stuck points against 11;
  - its checks and build time against the probe's (45 to 60s cold);
  - the probe's failed commands (§3) that recur.

  No scoring.
- [ ] **Step 4: Review and the suite.**
  - The final whole-branch review (opus) against the spec and this plan, with the sourcing rule in mind (every number a `Sourced` value or a labelled `Factor`; no silent guess; every message naming its fix); each fix committed with its tests.
  - Then one full suite, the only one in this milestone: `uv run pytest -q` (about 25 minutes; this milestone adds about 3, most of it `tests/test_router.py` and the router in `tests/test_m2c_examples.py`); expect all to pass. Run nothing else meanwhile; sweep stray python processes of your own afterwards (`pgrep -fl python`).
  - Before the suite, if `master` has moved since `r1` branched, merge `master` into `r1` first and run the suite on that.
- [ ] **Step 5: Close.**
  - The R1 spec: `**Status:** done (<date>, branch r1)` and an `## Outcome` section in A1's form: how it was built (tasks, reviews, the after-probe); the changes made during the build and review, grouped (holes, the drive's parts, rails, the head, the frame, NEMA 23, the cut, the drives rules, travel and reach, chains and feet, the example, help and skills), including this plan's Decisions that changed or settled the spec: 2 NEMA 23 takes M4, 19 `supply=` a plain number, 22 `force=` not `load=`, 23 four results per screw drive, 26 the crash case a warning, 33 an unrated foot refused, 35 the example described, 36 two help topics; the criteria (the table below, with the after-probe's numbers); the carry-overs.
  - The roadmap: after A1's row, `| **R1** Router drive parts and the tool tip (done <date>) | **done.** stated holes (every bought part's screws checkable; NEMA 23 takes M4); ball screws, DIN 69051 nuts, THK's BK/BF/FK/FF, Misumi's couplers; rated rails (MGN9 to HGR20); spindles, ER collets and cutters with the tip; Misumi T-slot (its catalog section in holds), T-nuts, brackets; NEMA 23 by model and supply with a brake; drag chains; rated feet; mech.BallScrewPair and drives' speed, thrust and holding with supply=, force=, counter=; cutting_force; turns over N slides with allow=; covers; feet_ok; examples/router | the **router** again: <calls> tool calls against about 105, <n> stuck points against 11 | A1 | L | new (2026-10-12) |`.
  - Main spec §10: a row after A1's: `| **R1 Router drive parts and the tool tip** | docs/superpowers/specs/2026-10-12-aicad-r1-router-drives-design.md: a router's bought parts with sourced data and checkable holes, the ball-screw drive's checks, the cut, three-axis travel, the working area, rated feet, examples/router | an agent designs a desktop router from catalogued parts whose drives, travel, area and stance are checked. **Done** (<date>; "Milestone R1: done", below) |`; "**Milestone R1: done**" after A1's carry-overs, in A1's form (what shipped as bullets, then the after-probe in one paragraph); "**Milestone R1 carry-overs:**" (the list below, with what the review and the after-probe add).
- [ ] **Step 6: Commit and merge:**

```bash
git add docs/superpowers/practice/router-probe-after/ docs/superpowers/specs/2026-10-12-aicad-r1-router-drives-design.md \
  docs/superpowers/roadmap-backcast-cnc-router.md docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "R1 close: the router after-probe (report against the router probe), the spec's Outcome, the roadmap and Milestone R1: done

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git checkout master && git merge --no-ff r1 -m "Merge R1: router drive parts and the tool tip

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

  Never push.

## Success criteria → their tests or evidence

| Spec §7 | Where |
|---|---|
| 1. Data: each new spec's values match the research's tables | Task 2 `tests/parts/test_r1_ballscrews.py::test_the_screws_carry_hiwins_diameters_and_the_lower_rating`, `::test_the_support_units_are_thks_envelopes`, `::test_couplers_by_kind_and_class`; Task 3 `tests/parts/test_r1_rails.py::test_the_blocks_carry_hiwins_ratings`, `::test_the_rails_screw_and_mass`; Task 4 `tests/parts/test_r1_tools.py` (stickouts, masses, power); Task 5 `tests/parts/test_r1_frame.py::test_the_profiles_are_misumis`, `::test_the_brackets_rating_is_misumis`; Task 6 `tests/parts/test_r1_nema23.py`; Task 10 `tests/mech/test_r1_chains.py::test_igus_series_08`, `tests/structure/test_r1_feet.py::test_the_rated_feet` |
| 1. Holes: every bought part's holes pass `screw_fits` with their screw and are read by `reach`; the flange nut's follow its data | Task 1 `tests/holes/test_r1_bought_holes.py::test_every_bought_parts_holes_name_their_screw`, `::test_the_nema_23s_holes_take_an_m4_through_and_are_reached`, `::test_the_flange_nut_draws_its_own_holes`; Task 2 `test_r1_ballscrews.py::test_a_screw_in_its_bk10_and_bf10_with_its_coupler`, `::test_the_nut_has_six_holes_for_its_m4_from_the_flanges_far_side`; Task 5 `test_r1_frame.py::test_a_bracketed_corner_fits_and_its_screws_are_reached` |
| 1. The ball-screw drive: 7,302rpm, about 4,082rpm, about 4.5kN (7,233rpm and 4.37kN on the 9.7 typical root: batch 7, audit m2), about 20mN·m, 3.2kN against 3.1kN | Task 2 `test_r1_ballscrews.py::test_the_research_worked_numbers`; Task 8 `tests/mech/test_r1_drives.py::test_the_speed_rule`, `::test_the_thrust_rule_and_the_crash_case`, `::test_a_vertical_ball_screw_back_drives_unless_held` |
| 1. `cutting_force`: 2.4, 9, 13, 17, 26, 35N and Sienci's 36N | Task 7 `tests/parts/test_r1_cutting.py::test_the_research_table`, `::test_sienci_s_maple_slot` |
| 1. The Y rapid (110mN·m at 1,500rpm) fails at 24V, passes at 48V | Task 8 `test_r1_drives.py::test_the_torque_at_24_and_48v` (108mN·m needed; 75.3 and 169mN·m); Task 6 `tests/parts/test_r1_nema23.py::test_the_23hs22_by_supply`, `tests/mech/test_r1_supply.py` |
| 2. `examples/router` builds clean with the checks above | Task 11 `tests/test_router.py` (all), `tests/test_m2c_examples.py::test_each_project_tests_clean[router]` |
| 2. `turns` over three slides matches the pairwise sweeps | Task 9 `tests/mech/test_r1_turns.py::test_three_slides_find_what_the_rectangle_finds` (the same position and location); `tests/mech/test_turns.py`, `test_two_axes.py`, `test_a1_turns.py`, `tests/test_plotter.py` unchanged |
| 2. `covers` names a shortfall | Task 9 `test_r1_turns.py::test_covers_names_the_shortfall_on_each_side` |
| 2. An extrusion in `holds` reads its catalog J | Task 5 `tests/structure/test_r1_extrusion.py::test_holds_reads_the_catalog_section`, `::test_the_cantilever_bends_as_its_catalog_section_says` |
| 3. `aicad catalog` finds every new kind; the help covers the cut, the tip and ball screws; a refusal names what to add | Task 12 `tests/test_r1_discovery.py` (all); the refusals: Task 1 `test_r1_bought_holes.py::test_a_spec_naming_no_screw_is_refused_naming_the_field`, Task 4 `test_r1_tools.py::test_an_8mm_shank_in_an_er11_is_refused_naming_collets_that_hold_it`, `::test_a_nose_no_maker_publishes_is_a_parameter`, Task 6 `test_r1_supply.py::test_a_nema_23_needs_its_supply`, Task 8 `test_r1_drives.py::test_a_ball_screw_with_no_supports_names_them`, Task 10 `test_r1_feet.py::test_an_unrated_foot_is_refused_naming_rated_ones` |
| 4. The after-probe | Task 13 `router-probe-after/project/REPORT.md` |

## Carry-overs

Left for later on purpose (each in the spec's Outcome at the close):

- **R2's stiffness chain:** `CarriageSpec.stiffness(preload)` (radial only: HIWIN publishes no lateral or reverse value), `BallScrewSpec.nut_k`, `EndSupportSpec.rigidity` and the cutter's stickout are carried for it, not read by any check.
- **A drag chain's runs:** only the bend is a body; the runs' tray must be kept clear by the design (its docstring says so). A deforming chain, as G2b's belt band, would sweep them.
- **A T-nut's real cavity:** the extrusion's slot is a straight channel and the nut its core; the wings under the lip and a joint's slip load are not modelled (no maker publishes a slot-6 nut's slip load).
- **`joint_ok` for brackets:** Misumi's allowable load per bracket is data; no check compares a joint's load with it.
- **Brake torques:** a braked model's brake is its holding torque, typical; a maker's brake figure would replace it.
- **`feet_ok` over the slides' ranges and under a cut:** it reads the machine as built.
- **`screw_fits` into a through-tapped hole** counts the engagement past the hole's far end (a T-nut's M5x10 reads 6.0mm in a 5.8mm nut): an existing behaviour, worth a check of its own.
- **A clone's derating:** HIWIN's ratings apply to HIWIN rails; an unbranded rail's derating (the research's judgement: fSL 3 to 5, Z0 or worse) is not carried.

## Self-review

- **Spec coverage.**
  - §1 holes: `hole.clearance(screw, d=)` (Task 1, Decision 1); screw fields on the six specs and NEMA 23 (Task 1, Decisions 2, 3); the flange nut's bug (Task 1); a refusal naming the field (Task 1).
  - §2 parts: ball screws, nuts, BK/BF/FK/FF, couplers (Task 2); rails with ratings, MGN15, HGR (Task 3); spindles, collets, cutters, the tip, the nose parameter, the 8mm-in-ER11 refusal (Task 4); extrusions, T-nuts, brackets, the catalog section in `holds` (Task 5); NEMA 23 curves by supply and the brake (Task 6); drag chains with L = S/2 + K and half-speed loops (Task 10); rated feet and `feet_ok` (Task 10).
  - §3 the drive: `BallScrewPair` in `Train`, `turns` and `drives` (Task 8, its train test); critical speed, DN, buckling, stall thrust against the support and the coupler, back-driving with brake, counterbalance and self-locking, accuracy reported, `supply=`, an external force (Tasks 6, 8; Decisions 19, 22 to 28).
  - §4 the cut: `cutting_force` with its coefficients, slot means and power cap (Task 7); a `Load` at the tip feeding `drives` (Task 8's `force=Load(...)`); `turns` over N slides with `allow=` (Task 9); `covers` (Task 9).
  - §5: `examples/router` (Task 11); `aicad help cutting`, the ball screws' help (`aicad help screws`, Decision 36), the catalog's kinds (Task 12's discovery), building-mechanisms' router section, machining-parts' pointer to `out/machine/` (Task 12).
  - §6 out of scope: nothing here models stiffness, plates, chatter, CNC lints or `reach` with a part removed.
  - §7: the table above.
- **Placeholders.** None in Tasks 1 to 10 and 12: their code and tests ran green together while planning (Measured, preamble). Task 11's example is described, not written (Decision 35): its axis is Task 12's recipe and Task 8's test axis, which pass, and its sizes are the probe's, with the rule for when the build disagrees. Task 12's README item for the router is to be written from the built example.
- **Type consistency.** The same names in every task: `hole.clearance(screw, fit, seat, recess, *, d, cbore)`; `screw_field_hint`; `BallScrewSpec.root`, `.pitch_d`, `.play`, `.lead_error`; `EndSupportSpec.style`, `.axial`; `CouplerSpec.torque`; `CarriageSpec.rail`, `.stiffness(preload)`; `stickout(cutter, holder, insert)`; `ExtrusionSpec.material`, `catalog_section()`; `MotorTorque.at_supply(rpm, supply) -> (fraction, volts, past)`; `Drives.supply`, `.force`, `.counter`, `.rule`, `.expanded()`; `_pullout(torque, speed_rpm, supply)`, `_no_curve(torque, speed_rpm, decl, drive)`, `_supply_fix(torque, decl)`; `_Axis` and the rule functions `(node, decl, axis, ...)`; `RigidSweep.allow` as `(cutter, part, depth_mm)` tuples; `_Grid(across, along, n, bent, rigid, others)`, `_Grid.moves(part, i) -> float`; `Slide.half(position)`, `Slide.chains`; `DragChain.bend(position)`; `FootSpec.load_min`, `.load_max`, `.window()`; `feet_ok(machine)`, `shares(points, centre)`.
- **Names that differ from the spec, on purpose:** `supply=48` (a plain number, Decision 19), `force=` (Decision 22), `aicad help screws` (Decision 36), `C3D_201` standing for the brief's 6mm cutter (Task 11), `NEMA23_M_2222` and `COUPLER_SLIT_25_6_35X8` (underscores, so `aicad catalog m2` finds only M2 screws).
