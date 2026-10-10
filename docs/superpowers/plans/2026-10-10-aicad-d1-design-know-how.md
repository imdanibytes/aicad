# D1: design know-how for printed mechanisms — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the probes' remaining stuck points into catalog data, helpers and checks: bought-in parts as modelled, sourced `aicad.parts`; nut traps (`hole.nut_trap`, `[fits] nut`, `screw_fits` into a nut); linear-bearing bores with a shoulder; tool reach (`reach`); slides and lead screws proved over their stroke (`mech.Slide`, `mech.LeadScrewPair`, `turns`); clearer addressing and messages; and the skills that teach them, so a fresh agent builds the D1 focus stage recalling no bought-in dimension from memory.

**Architecture:** `aicad.parts` is a new pure package: `data.py` holds every bought-in part's sourced numbers (`Sourced` values, the cards' own type) and the lookups that refuse unknown sizes (`bad-part`); `motors.py`, `screws.py`, `linear.py`, `rotary.py` are ordinary `Part`s (`process = "none"`, a material, ports) built from core features. The catalog lists them (`all_items()`), the `nema_motor` card and `aicad.parts.Nema` read the same constants. The hole vocabulary gains a `"hex"` segment and the nut-trap tool (`kernel/holes.py`), a bore with a shoulder, and `screw_fits` into a nut. `reach` is a pure declaration (`aicad.reach`, `aicad.checks.Reach`) whose envelopes the kernel cuts against every part (`kernel/reach.py`). The mech kit gains `Slide` and `LeadScrewPair`; `RigidSweep` gains a straight-line motion (`Shift`) and a continuous refinement that bisects between samples by the 1-Lipschitz bound of a translation, so a stroke collision anywhere is found. Help pages (`addressing`, `api`, `materials`) are pure text with built snippets.

**Tech Stack:** Python 3.14, build123d/OCP (kernel only: `BRepPrimAPI_MakeCylinder`, `BRepAlgoAPI_Common`, `BRepExtrema_DistShapeShape`, the existing `_prism`/`revolve` tool builders), the aicad CLI and MCP server, pytest.

**Spec:** `docs/superpowers/specs/2026-10-10-aicad-d1-design-know-how-design.md` (approved 2026-10-10; binding). The probe: `docs/superpowers/practice/d1-probe/project/REPORT.md` and its model `parts/` (`stage.py`, `bought.py`, `dims.py`, `carriage.py`, `frame.py`, `motor_plate.py`, `base_plate.py`, `cover.py`). Research: `docs/superpowers/research/research_notes/Design know-how for printed mechanisms/` (`bought_in_parts.md`, `assembly_rules.md`, and the G2, L1 and M6a after-probe reports). Models for style: `docs/superpowers/plans/2026-10-09-aicad-g2a-helices.md`, `docs/superpowers/plans/2026-10-08-aicad-l1-layout-measure.md`.

## Measured while planning (2026-10-10, OCCT 8.0.1, `uv run python tools/quiet.py`)

The probe's stage (`parts/stage.py`, copied to the planner's scratchpad, not kept), evaluated at `travel` 0 and 70mm (0.73s each), with the default reach envelope this plan gives an M3 socket head in a counterbore: a Ø3.82mm shaft (DIN 911's 2.5mm key, 2.82mm across corners, + 1mm) 56mm long (its long arm, l1) from the head's top along the screw's axis outward, then a Ø20 x 20mm hand zone; each tested by `BRepAlgoAPI_Common` against every non-`Tool` child:

- The motor screws (`MotorPlate.motor_holes`, up from below into the motor, at (±15.5, ±15.5)):
  - **travel 0 (carriage lowered):** the two front screws (y = −15.5) clear; the two back screws (y = +15.5) clear for the key, but their hand zone meets the frame's spine (738.5mm³ each): the spine's front face is 6.5mm behind them.
  - **travel 70 (raised):** the front screws' keys meet the carriage (183.4mm³ each) and their hand zones too (120.7mm³); the back screws as at travel 0, plus the carriage.
- With a ball-end key (tilts 12.5deg and 25deg at 12 azimuths), the back screws stay blocked at both travels (the spine, the rods and the lead screw crowd them); the front ones clear straight at travel 0.
- 25 tilts x 4 screws: 170 booleans in 0.45s at travel 0, 356 in 1.32s at travel 70 (boxes first).

So the spec's §9 sentence ("fails ... at the carriage's lowered position and passes when it's raised") is the probe's report reversed: the probe found the motor screws blocked with the carriage **raised** (`-o travel=70mm`, REPORT §1 and stage.py's docstring). Decision 22.

## Decisions made while planning

Where the spec is open, or conflicts with the code, this plan decides (each consistent with the spec's principles: bought-in parts are parts, sourced or labelled, one more motion kind, messages name the real fix):

1. **`aicad.parts` is pure and holds the data.** `aicad/parts/data.py` (sourced tables, lookups, `PartError`) and the part modules import only `aicad.core`, `aicad.catalog`, `aicad.cards`, `aicad.hole`, `aicad.thread`, `aicad.profile`; `tests/test_meta.py`'s `PURE` gains `"aicad.parts"`. The catalog reaches the parts lazily (`catalog.all_items()` imports `aicad.parts.data` inside the function), so `aicad.catalog` never imports `aicad.parts` at load.
2. **Every dimension is a `Sourced` value** (`aicad.cards`' type: a `Quantity` with its `Source`), so "a `source` per dimension" is the cards' mechanism, not a new one. A value from a vendor listing or a search summary is on a `Source` of kind `"typical"` (so `.typical` is True) and the catalog says "typical, check your part". A bought-in item a user declares takes plain lengths and one `source` string.
3. **The NEMA data's owner is the card module.** The `nema_motor` card already holds NEMA 17 and 23's face values; Task 1 adds the shaft's length, flat length and across-flats (MOONS p. 37 and p. 43) as constants there, Task 3 makes them fields of the card's specs, and `aicad.parts.data.nema()` reads those very objects (`nema(17).flange is nema_motor.FLANGE_17`). NEMA 14 lives in `aicad.parts.data` only: the card keeps its two faces (its tests and research), so nothing disagrees.
4. **NEMA body lengths are the spec's families,** labelled: NEMA 17 20 (typical: no primary drawing of a 20mm "pancake"), 34, 40, 48 (Leison/Hanpose), 60 (typical: MOONS' longest is 62.8mm max); NEMA 14 27.3, 36, 55.5 and NEMA 23 39, 45, 55, 77, 112 (MOONS' maxima). Defaults 36, 40 and 55. Another length is `bad-part`, listing these.
5. **The motor's frame:** the flange face at z = 0, +z out of it (the shaft side), the body behind it (−z); the shaft from the pilot's face 24mm (MOONS: "from boss face"), its D-flat the last 15mm, flat facing +y. The connector is a 16 x 11 x 7mm keep-out box on −y at the rear (typical: the research's reading of MOONS' 7/11/16 callouts).
6. **Couplers: helical only,** D19 x L25 (vendor-typical), set screws M3 4.5mm from each end (typical: no dimensioned source). Jaw and Oldham couplers have no sourced data and are `bad-part` naming that; an Oldham coupler is a printed part (the lead-screw recipe).
7. **Lead screws:** `"Tr8x2"` (ISO 2904's form, pitch 2, one start, lead 2: the brief's screw) and the vendors' `"Tr8x8(P2)"` (pitch 2, four starts, lead 8, typical), any `thread.trapezoidal` designation, and `"TrDxL(PP)"` for a multi-start one; the rod is the major diameter (the thread cosmetic: designation, lead and length on the part).
8. **The T8 flange nut's holes are `hole.clearance(M3, "loose")` (3.6mm)** standing for the vendors' 3.5mm, so `screw_fits(through=nut.screws)` takes them; its body is Ø10 (the vendors' "small diameter"; the probe's 10.2 was memory).
9. **Linear bearings' grooves are data and ports, not cut:** `groove_pitch` 17.5mm (MYT's B, taken as centre to centre, which puts the grooves 2.75mm from each end as the research infers), two ports `groove_a`/`groove_b`. A 0.35mm-deep groove changes no clearance check.
10. **Ball bearings are catalog `Bearing`s** (`BallBearingSpec(Bearing)`, kind `"bearing"`), so `hole.bore`, `fit()` and the `fitting-parts` skill take them as today; `BEARING_608` is unchanged and still listed. Shoulders: NSK E126h's open-bearing `da min` and `Da max` (608: 10.0 and 20.0), the shielded ones beside them (10.5, 19.0); NTN's 12.2 `da max` for 608 only.
11. **Pillow blocks are typical with ranges** (`Sourced.tolerance` holds the vendors' spread: KFL08 hole pitch 36 to 37mm, holes 4.8 to 5mm); KP08's axis height (15mm) has no source at all and says so.
12. **`[fits] nut` applies on every process** (a nut pocket always needs play; `[fits]` is shared by every process, `aicad.profile`'s docstring), default 0.3mm total on the across-flats (BOSL2/NopSCADlib practice, the research's 0.3 to 0.4mm), a `Profile.nut_allowance` field read like `[fits] hole`.
13. **A nut trap is `[optional inset bore] + hex pocket + clearance bore`.** `hole.nut_trap(screw, depth=None, slot=None, roof="bridge", inset=None, fit="normal")`: the pocket is a `"hex"` segment (across flats `nut_af + [fits] nut`), `depth` (default `nut_h + 0.5mm`) deep, then the screw's `hole.clearance` bore through. `slot="+u"|"-u"|"+v"|"-v"` (the drilled face's frame) cuts a drop-in slot from the pocket out of the part, its width the pocket's across-flats, its height the pocket's depth, the hex turned so two flats run along it. A captive (slotted) nut lies buried, so the spec's signature gains `inset=` (how far below the face the pocket starts, the bore running to it): required with `slot=`, refused without (an unslotted buried pocket cannot be filled).
14. **"Flats-up" is read as the printable roof.** Across a horizontal FDM axis the hex turns one flat toward the print direction (a short bridge of the pocket's across-flats, keyed `clip` as a teardrop's top is, so the overhang lint leaves it out up to `CLIP_BRIDGE_MAX`); across any other axis two flats run along the face's u (a flat faces ±v), or along the slot. A vertical axis has no overhang either way.
15. **`roof="bridge"` where a bridge is needed.** NopSCADlib's `supported` layer matters only when the pocket's floor is a ceiling in the print: the axis vertical and the hole drilled along the print direction (the pocket's mouth faces the bed, the screw's bore leaving it away from the bed: the spec's "opens away from the bed"). There the bore starts one `layer_height` above the pocket's floor; elsewhere `"bridge"` adds nothing. `roof=None` never adds it.
16. **`screw_fits(..., into=<nut trap>)` measures the nut along the screw.** The pocket spans `[inset, inset + depth]` from the trap's mouth; a trap drilled the screw's way has the nut pulled to the pocket's near end (`along + inset`), one drilled from the far side to its far end's floor (`along − inset − depth`), and either way facing works (a trap is drilled from whichever face the nut goes in). The screw's tip must reach one pitch past the nut's far face; a blind trap (`Holes(depth=)`) caps it at the bore's end ("not hit the pocket's floor"). The failure names the stock length that fits, as today.
17. **`hole.bore(..., shoulder=)`:** `True` takes the item's own lip (a ball bearing's `Da max`; a linear bearing's typical lip midway between rod and outside, LM8UU 11.5mm, as no maker gives a housing shoulder), a length gives the lip's diameter. The pocket is a `seat` segment as deep as the bearing is long (its `od` + the fit), the lip a `wall` segment through (+ `[fits] hole` on FDM). It brings `under seat` (the lip's thickness ≥ the profile's `min_wall`): the "wall check" §9 names. `shoulder` with a shaft or a bare diameter is `bad-hole`.
18. **`reach` takes holes and ports.** A `hole.clearance` `Holes` of a direct child (each of its holes), or a frame or datum port of a direct child whose `hardware` is a `Bolt` (the head at the frame's origin, the screw along −n: a coupler's set screw). The default tool by the screw: a `Bolt` (socket or ISO 10642 flat head, both hex drives) a DIN 911 key of ISO 4762's size for its thread (conservative for a flat head, whose key is one size smaller); a `WoodScrew` or `UNC6_32` (Phillips) a PH1 up to 3.6mm (#6-32's 3.5mm), PH2 above. Blockers are every direct child but `Tool`s, the hole's own part included (a head at the bottom of its own pocket is blocked).
19. **The hand zone is Ø20 x 20mm** (the spec's Ø20; its length typical). A thumb screw's finger zone is Ø(knob + 20mm) x 20mm.
20. **`ball_key(angle=25*deg)` allows, never demands, a tilt:** the straight envelope first, then tilts of angle/2 and angle at 12 azimuths; the first clear one passes and is named. With the default tool a failure tries the same tilts only to name `tool=ball_key()` in the fix.
21. **A reach failure's fix:** shaft blocked → "an access hole ≥ Ø<shaft rounded up to 0.5mm> through <part>", and `ball_key()` when a tilt clears; only the hand zone blocked → "a longer key: room ≥ <mm>" (where the blocker ends along the axis, plus the hand zone) when that is within 150mm, else the access hole. `tool-blocked` is its code.
22. **§9's reach test pins the probe's real finding.** The test (Task 7) builds the probe's own parts with the motor plate's screws drilled as a front and a back pair: the front pair passes `reach` with the carriage lowered and fails, naming the carriage, raised; the back pair fails at both (the spine, conservatively: the Measured section). The spec's "lowered fails, raised passes" contradicts the probe it cites.
23. **`Shift` and `Moved` are the straight-line motion.** `aicad.checks.Shift(vector)` moves a unit in the checking assembly's own axes (`_motion_trsf` conjugates it by the assembly's placement); `Moved(label, moves)` is "these parts at another position" for `reach(..., at=)`. `Slide.to(position)` makes one.
24. **`mech.Slide(part, along, range, *, at=None, carried=(), rides=())`** is a value: `at` (default the range's start) is where the part is built along `along`; `carried` parts move with it; `rides` (rods, a rail, the lead screw) are never swept against the moving parts (they touch by design). A Slide is a lead-screw link's b (the screw drives the slide's part along `along`) or swept alone (`turns(self, slide)`). A Slide as a Train's *first* input is left out: no D1 design drives a gear from a carriage, and a rack's carriage is already `carried`.
25. **`mech.LeadScrewPair(screw, nut=None)`:** `screw` a `LeadScrew` part or a `LeadScrewSpec`, `nut` a `FlangeNut` or its spec (its thread must be the screw's diameter: `bad-gear`, the kit's code). Its relation is a new kind, `"lift"`: b travels −h·lead per turn of a along a's own z (a right-hand screw turned counterclockwise about +z draws its nut toward −z), moved as `Spin(shift=(0, 0, s), carrier=screw)`; a carried part follows its member's carrier. The screw and its nut are never swept against each other (they are threaded together).
26. **A stroke's sweep checks moving against still.** For a slide, and for a train with a lift link: every translating unit (the slide's part or the nut, and their carried parts, patterns expanded) against every direct child that does not move, is no `Tool` and is not in `rides`; the gear links' own pairs as before; `also=` adds. Default `over`: the slide's whole range; a train's needs `over=` (a length is the travel member's change, `train.input_for`). 10 steps, both ends sampled.
27. **Continuous by bisection.** A translation is 1-Lipschitz: between samples t_k and t_{k+1} a pair's distance can fall at most by the displacement. `RigidSweep(between=, ts=, stroke=)`: where d_k + d_{k+1} ≤ (t_{k+1} − t_k)·stroke the kernel bisects (`between(t)` gives the motions) until the pair is proved apart or touches, down to 0.1mm of stroke. A box-pruned pair is skipped only when its box gaps pass the same bound. A stroke failure's code is None (a plain failed check, as `no_interference`'s), naming the position.
28. **The load-path note is a new info lint, `load-path`** (origin `kits.mech`, ALLOWABLE as every lint): a `FlangeNut` jointed by its `flange` port whose flange face looks down (its n within 45deg of world −z) carries its mating part hanging from its screws. §7's "new codes" lists error codes; an info is advisory.
29. **`Rack.for_stroke(spec, stroke, pinion, margin=None)`** (a classmethod giving a length): stroke + the pinion's tip diameter + 2·margin (default one transverse pitch), rounded up to whole pitches: the pinion's tip circle stays over teeth at both ends.
30. **Messages.** The split-face refusal (`kernel/evaluate.py`'s "anchor it on a datum instead" hint), `xyz`'s pattern refusal (`core/xyz.py` `PATTERN`), the off-plane point (`kernel/points.py`) and `screw_fits`' "each screw needs one of each" end with " (aicad help addressing)". `Holes.through(<Datum>)` drills from the datum's plane along −n; a datum off the body drills from the first material it meets. A teardropped spec hole that fails `insert wall` or `pilot wall` is re-read round: when the round hole passes, the fix is "Holes(..., teardrop=False) keeps it round".
31. **The NEMA card accepts a teardrop:** a pilot whose two spans differ is measured by its round part (`Measure.round_wall`: the cylinders' radius and axis, all coaxial, else "not round"), and passes when that fits and the hole holds the boss's circle every way (the teardrop's point outside it; a D or a slot fails). `bolt-square` centres on the round part.
32. **`card-available` skips class bodies that assign `process = "none"`** (a bought-in part's docstring), by `ast`; a module docstring still counts.
33. **`aicad help materials`** lists the built-in materials with densities and says `[materials.<name>]` adds or overrides; `aicad help api` lists `aicad.__all__` by module and the subpackages' `__all__` (`aicad.parts`, `aicad.hole`, `aicad.thread`, `aicad.kits.mech`); both generated, never hand-kept.
34. **The new skill `building-mechanisms`** matches `kits = ["mech"]` and the hardware kinds `motor`, `linear_bearing`, `lead_screw`, `flange_nut`, `rod`, `rail`, `carriage`, `shaft_support`, `bearing_block`, `coupler`, `pillow_block` (each bought-in part's main port carries its spec as hardware). Its Check ids: `bought-in`, `guide-rods`, `bearing-retention`, `lead-screw`, `motor-mount`, `stroke`, `reach`, `nut-traps`, `load-path`.
35. **`examples/stage`** is a lead-screw focus stage built from `aicad.parts` (motor, coupler, Tr8x2 screw, T8 nut, two rods, four LM8UU), nut traps, shouldered bearing pockets, `reach` on every screw and a `turns(self, train, over=60mm)` stroke check: the after-probe's reference.

## File structure

- `src/aicad/parts/__init__.py` (new): the package's names (data items and Part classes); its docstring is the reference.
- `src/aicad/parts/data.py` (new, pure): `Source`s, the spec classes (`NemaSpec`, `CouplerSpec`, `LeadScrewSpec`, `FlangeNutSpec`, `RodSpec`, `LinearBearingSpec`, `ShaftSupportSpec`, `BearingBlockSpec`, `RailSpec`, `CarriageSpec`, `BallBearingSpec`, `PillowBlockSpec`, `HexKey`, `Screwdriver`), the lookups, the constants, `ITEMS`, `PartError` (`bad-part`).
- `src/aicad/parts/motors.py` (new): `Nema`, `Coupler`. `src/aicad/parts/screws.py` (new): `LeadScrew`, `FlangeNut`. `src/aicad/parts/linear.py` (new): `Rod`, `LinearBearing`, `ShaftSupport`, `BearingBlock`, `Rail`, `Carriage`. `src/aicad/parts/rotary.py` (new): `BallBearing`, `PillowBlock`.
- `src/aicad/catalog/__init__.py`: `all_items()`, `lookup()` over it.
- `src/aicad/actions.py` (`catalog_item`), `src/aicad/replies.py` (`catalog_text`, the "your own:" lines per kind).
- `src/aicad/process.py` (`MATERIALS`: brass, fr4), `src/aicad/profile.py` (`[fits] nut`, `nut_allowance`).
- `src/aicad/cards/nema_motor.py`: MOONS sources, shaft fields, the teardrop pilot. `src/aicad/cards/_core.py` (`Measure.round_wall`), `src/aicad/kernel/cards.py` (`KernelMeasure.round_wall`).
- `src/aicad/hole/spec.py` (`"hex"` segment, `"nut"` allowance, nut-trap fields), `src/aicad/hole/make.py` (`nut_trap`, `bore(..., shoulder=)`), `src/aicad/hole/checks.py` (the nut's engagement), `src/aicad/hole/help.py`, `src/aicad/core/features.py` (`Holes` roles `pocket`, `slot`; `.through(<Datum>)`), `src/aicad/kernel/holes.py` (the nut-trap tool), `src/aicad/kernel/hole_checks.py` (`screw_fits` into a nut; the teardrop fix), `src/aicad/kernel/ops.py` (`DERIVED_ROLES`), `src/aicad/kernel/evaluate.py` (datum-drilled holes; the split hint).
- `src/aicad/reach.py` (new, pure): tools and `reach()`. `src/aicad/checks.py`: `Shift`, `Moved`, `Reach`, `RigidSweep(between=, ts=, stroke=)`. `src/aicad/kernel/reach.py` (new): `measure_reach`. `src/aicad/kernel/measure.py`: `Shift` in `_motion_trsf`, `Reach` dispatch, the continuous refinement.
- `src/aicad/kits/mech/slide.py` (new): `Slide`, `LeadScrewPair`. `src/aicad/kits/mech/train.py`, `checks.py`, `parts.py` (`Rack.for_stroke`), `help.py`, `__init__.py`.
- `src/aicad/lints.py` and `src/aicad/kernel/lint.py`: `load-path`.
- `src/aicad/help_pages.py` (new, pure): `addressing_text`, `api_text`, `materials_text`.
- `src/aicad/_build.py` (`card-available`), `src/aicad/cli.py`, `src/aicad/mcp_server.py`, `src/aicad/__init__.py`, `src/aicad/diagnostics.py`, `src/aicad/skills/__init__.py`.
- Skills: `src/aicad/skills/building-mechanisms/` (new), `housing-electronics`, `designing-for-fdm`, `fitting-parts` (resources).
- `examples/stage/` (new). `README.md`.
- Docs: main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` (§4.2 codes, §10), `docs/superpowers/occt-issues.md` (OCCT-046 onward as found), the roadmap, the D1 spec's Outcome (Task 10).
- Tests: `tests/parts/` (new), `tests/holes/test_nut_trap.py`, `tests/holes/test_bearing_bore.py`, `tests/reach/` (new), `tests/mech/test_slide.py`, `tests/mech/test_lead_screw.py`, `tests/addressing/` (new), `tests/test_help_pages.py`, `tests/skills/test_d1_recipes.py`; edits listed per task.

## Global Constraints

From the spec (verbatim):

- "**Bought-in parts are parts.** A catalog item can be placed as a modelled body with ports, so the agent mates it, checks interference and measures against it. The body follows NopSCADlib's vitamins."
- "**Sourced or labelled.** Every dimension cites its drawing or standard. Vendor-only values say "typical" and are never presented as standard."
- "**One more motion kind, not a new system.** Slides and lead screws join `Train` and `turns` (G2a), so carriages are proved over their stroke the same way gears are."
- "**Messages name the real fix,** and the addressing rules live on one help page."
- Each `aicad.parts` part is "a `Part` with: `process = "none"` and a material, so mass is real; a simple but dimensionally correct body; ports that name its mating faces and axes; a `source` per dimension."
- §9 numbers, pinned by tests: "NEMA 17: 42.3, 31, Ø22 x 2, a 5 x 24 shaft with a 15 x 4.5 flat, M3 4.5 deep"; "LM8UU: 8 x 15 x 24, groove pitch 17.5"; "the 608 shoulder minimum of 10.0"; "DIN 911 2.5mm key: 56/18"; "the M3 nut trap pocket: 5.5 + 0.3".
- "**The pocket** is the ISO 4032 nut's across-flats plus `[fits] nut` (new key; 0.3mm total on FDM, from BOSL2 and NopSCADlib practice and the research's 0.3–0.4mm). It is a hex oriented flats-up when its axis is vertical." (Decision 14 reads "flats-up".)
- "**Depth** defaults to the nut's thickness plus 0.5mm."
- "`roof="bridge"` adds the one-layer sacrificial bridge over the screw hole (NopSCADlib's `supported`). `roof=None` leaves it open." "**The screw's clearance bore** continues from the pocket."
- "`screw_fits(..., into=<a nut trap>)` works: engagement is through the nut; the screw must reach past the nut by at least one pitch and not hit the pocket's floor."
- "`hole.bore(LinearBearing | BallBearing, fit=)` takes linear bearings. Press fit is the G2a/M6a FDM bore table. A `shoulder=` option leaves a retaining lip at one end."
- reach: "**Socket heads:** the screw's hex key (DIN 911: M3 → 2.5mm key, short arm 18mm), as a Ø(key across-corners + 1mm) shaft for `room` (default: the key's long arm, l1), plus a Ø20mm hand zone beyond." "**Flat and pan heads:** a PH1 or PH2 screwdriver by size (Wiha PicoFinish: shaft Ø + handle Ø)." "**Thumb screws:** a Ø(knob + 20mm) finger zone." "`tool=ball_key(angle=25*deg)` allows a cone instead of a straight shaft." "A failure names the screw, the part in the way, where (Task 6 of L1 style: point and faces), and the fix: a longer key, a ball-end key, or an access hole of a given diameter through the named part." "`reach(..., at=train_or_slide_position)` checks reach at a given carriage position." "Hex-key dimensions are sourced (DIN 911, Böllhoff). Screwdriver handles and the hand zone are typical, and the help says the check is conservative."
- "`mech.Slide(part, along, range)` is a prismatic member, for a carriage on rods or rails." "`mech.LeadScrewPair(screw, nut)` is a link: travel = lead × turns." "`mech.turns(self, slide_or_train, over=stroke)` sweeps the stroke with carried parts (G2a's sweep, a straight-line motion), with both ends sampled. A collision anywhere along the stroke fails, naming the position." "`Rack.for_stroke(spec, stroke, pinion, margin=)` (G2a carry-over) gives the rack length that keeps the pinion engaged over the stroke." Load path: "put the flange under the carriage so the load bears on it".
- "`aicad help addressing` is one page of how faces, patterns, points and frames are named and when each is refused ... Each rule comes with a built snippet. Refusal messages that touch these rules end with "(aicad help addressing)"." "`Holes.through(<a datum frame>)` is accepted for a plane datum." "A teardropped hole that fails a wall check names `teardrop=False` when the round hole would pass." "The NEMA card accepts a teardropped pilot on FDM." "`card-available` fires only when a card's keyword appears outside a class whose `process` is `"none"`." "`--no-skills` also drops the cards block." "`aicad help api` lists the exported names by area. `aicad help materials` lists the materials and their densities."
- Error codes: "`bad-part`, new: a bought-in part with an unknown size or variant, listing the sizes that exist." "`tool-blocked`, new: a `reach` failure."
- Out of scope (spec §8): G2b; 2020/2040 extrusions; sliding-door and latch kits; physics; a core `Slide` joint; board hole patterns.
- Success criteria (spec §9) are pinned by the tests in "Success criteria → their tests or evidence".

Project rules:

- **Purity:** `aicad.catalog`, `aicad.parts` (data and parts), `aicad.reach`, `aicad.help_pages` and the mech kit are pure Python and never import OCP or `aicad.kernel` (`tests/test_meta.py`'s `PURE`; Task 1 adds `"aicad.parts"`, Task 6 `"aicad.reach"`, Task 8 `"aicad.help_pages"`). Kernel work goes in `src/aicad/kernel/`.
- **Old behaviour:** unchanged except where the spec changes it. Every edit to an existing test is listed in its task with its reason; no other existing test may change. If a test outside the list fails, the change is wrong, not the test (stop and report).
- **Errors:** every refusal is an `AicadError` with a code, at the user's line (`caller_source()`), naming the fix. No stray built-in exceptions (`tests/test_errors.py`). Every new code goes in a set in `aicad.diagnostics` and in main spec §4.2, in the task that introduces it (`tests/test_meta.py`).
- **Units:** lengths are `Quantity` (`mm`), angles `deg`; internals compute in floats (mm, radians) and return Quantities.
- **Interfaces:** the CLI and MCP give the same text; the reply schema stays 1; JSON keys are only added.
- **OCCT:** run OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` (next free ID: OCCT-046), with its Index row, in the same commit as its guard.
- **Tests:** run with `uv run pytest <files> -q`, targeted files only. Only one full suite in the milestone (about 20 minutes): the controller runs it in Task 10. Keep new tests fast: share built parts through module-scoped fixtures (`@pytest.fixture(scope="module")`), and build an assembly once per test file where several tests read it. Never run two suites at once; sweep stray python processes of your own afterwards (`pgrep -fl python`).
- **Size caps:** each `SKILL.md` stays at 130 lines or fewer (`tests/test_skills.py:99-108`; housing-electronics is at 130 today, so its recipes go in its resources).
- **Commits:** local only, never push, on branch `d1`. Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Size:** build the product; once a feature is correct and tested, stop. Evaluation is one after-probe session (Task 10), no scored harness.

## Names used in every task

| name | where | task |
|---|---|---|
| `PartError` (`bad-part`); `nema(size=17, length=None) -> NemaSpec`, `coupler(d1=5*mm, d2=8*mm, kind="helical") -> CouplerSpec`, `lead_screw(designation="Tr8x2") -> LeadScrewSpec`, `flange_nut(name="T8") -> FlangeNutSpec`, `rod(d=8*mm) -> RodSpec`, `linear_bearing(name) -> LinearBearingSpec`, `shaft_support(name)`, `bearing_block(name)`, `rail(name)`, `carriage(name)`, `ball_bearing(name) -> BallBearingSpec`, `pillow_block(name)`, `hex_key(s) -> HexKey`, `key_for(screw) -> HexKey`, `screwdriver(tip) -> Screwdriver`; `HAND_D`, `HAND_L`, `FINGERS` | `aicad.parts.data` | 1 |
| spec fields: `NemaSpec(size, length, lengths, flange, bolts, pilot, pilot_h, shaft, shaft_length, flat_length, flat, tapped, flange_hole, screw, connector)` `.pattern() .name .part`; `LinearBearingSpec(name, bore, od, length, groove_pitch, groove_w, groove_d)` `.grooves()`; `BallBearingSpec(name, bore, od, width, shaft_shoulder, housing_shoulder, shaft_shoulder_shielded, housing_shoulder_shielded, flange_d=None, flange_w=None)`; `FlangeNutSpec(name, thread_d, flange_d, flange_t, length, body_d, holes, hole_d, pcd)` `.pattern()`; `LeadScrewSpec(name, d, pitch, starts)` `.lead .thread`; the rest as Task 1 lists | `aicad.parts.data` | 1 |
| every spec: `kind` (ClassVar), `aliases`, `words`, `values() -> dict`, `sources() -> dict[str, str]`, `typical`, `part` (the call), `bought_in = True` | `aicad.parts.data._BoughtIn` | 1 |
| `all_items() -> list` | `aicad.catalog` | 1 |
| `Nema(size=17, length=None)` ports `face`, `shaft`, `shaft_tip`, `screws`; `Coupler(d1, d2, kind)` ports `end_a`, `end_b`, `seat_a`, `seat_b`, `set_a`, `set_b`; `LeadScrew(designation, length)` ports `bottom`, `top`; `FlangeNut(name)` ports `flange`, `screws`; `Rod(d, length)` `bottom`, `top`; `LinearBearing(name)` `bottom`, `top`, `groove_a`, `groove_b`; `ShaftSupport(name)` `base`, `axis`, `screws`; `BearingBlock(name)` `base`, `top`, `axis`, `screws`; `Rail(name, length)` `base`, `top`, `screws`; `Carriage(name)` `top`, `screws`; `BallBearing(name)` `bottom`, `top`; `PillowBlock(name)` `base`, `axis`, `screws`; each `.spec` | `aicad.parts` | 2 |
| `SHAFT_L_17`, `FLAT_L_17`, `FLAT_17`, `SHAFT_L_23`, `FLAT_L_23`, `FLAT_23`, `MOONS_17`, `MOONS_23`; `NemaFace.shaft_length .flat_length .flat`; `Measure.round_wall(role) -> (Quantity, point)` | `aicad.cards.nema_motor`, `aicad.cards._core`, `aicad.kernel.cards` | 1, 3 |
| `Profile.nut_allowance` (`[fits] nut`, 0.3mm) | `aicad.profile` | 4 |
| `hole.nut_trap(screw, depth=None, slot=None, roof="bridge", inset=None, fit="normal") -> HoleSpec` (purpose `"nut_trap"`, `.slot .roof .inset`); `Segment("hex", ...)`; `Holes` roles `pocket`, `slot` | `aicad.hole`, `aicad.core.features` | 4 |
| `nut_trap_tool(feature, f, centre, segments, blind, index, resolved, direction, layer) -> TaggedShape`, `_slot_tool`, `SLOT_RUN` | `aicad.kernel.holes` | 4 |
| `nut_geometry(spec) -> (inset, depth, nut_h, pitch)`; `_nut_fits(node, decl, t_holes, i_holes, t_built) -> Outcome` | `aicad.hole.checks`, `aicad.kernel.hole_checks` | 4 |
| `hole.bore(item, fit="snug", shoulder=None)` | `aicad.hole` | 5 |
| `Shift(vector)`, `Moved(label, moves)`, `Reach(holes, tool, room, at)` | `aicad.checks` | 6 |
| tools: `KeyTool(key=None, room=None, tilt=0.0)`, `DriverTool(driver=None, room=None)`, `FingerTool(knob_d)`; `hex_key(size=None, room=None)`, `ball_key(angle=25*deg, size=None, room=None)`, `screwdriver(tip=None, room=None)`, `thumb_screw(knob_d)`, `tool_for(screw)`, `envelope(tool, screw, room=None) -> tuple[Piece, ...]`, `tool_text(tool, screw, room=None)`, `head_top(spec, screw)`, `Piece(start, length, d, what)`; `reach(holes, tool=None, room=None, *, at=None, name=None) -> Reach` | `aicad.reach` (exported from `aicad`: `reach`, `ball_key`, `hex_key`, `screwdriver`, `thumb_screw`) | 6 |
| `measure_reach(node, decl, profile) -> CheckResult` | `aicad.kernel.reach` | 6 |
| `Slide(part, along, range, *, at=None, carried=(), rides=())` `.to(position) -> Moved .moving .stroke .vector`; `LeadScrewPair(screw, nut=None)` `.lead .hand .travel(angle)`; `Train(links, same_shaft=(), carried=(), rides=())` `.driver(member)` `.along(member)` `.rides`; kind `"lift"`; `turns(self, slide)`, `turns(self, train, over=<length or angle>)` | `aicad.kits.mech` | 7 |
| `RigidSweep(..., between=None, ts=(), stroke=0.0)`; `Rack.for_stroke(spec, stroke, pinion, margin=None) -> Quantity` | `aicad.checks`, `mech.parts` | 7 |
| lint `load-path` (info) | `aicad.lints`, `aicad.kernel.lint` | 7 |
| `addressing_text()`, `api_text()`, `materials_text()`; `ADDRESSING = " (aicad help addressing)"`; URIs `aicad://reference/addressing`, `/api`, `/materials` | `aicad.help_pages`, `aicad.mcp_server` | 8 |
| codes `bad-part` (Task 1), `tool-blocked` (Task 6), `load-path` (Task 7) | `aicad.diagnostics` | 1, 6, 7 |

## The numbers (shared by Tasks 1 to 7)

All mm. Sources are the research's (`bought_in_parts.md`, `assembly_rules.md`), each with its URL in `aicad/parts/data.py`.

- **NEMA** (MOONS hybrid stepper catalog, https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf; the card's own sources for 17/23's face):
  - 17: flange 42.3, bolts 31 (M3, 4.5 deep), pilot 22 x 2, shaft 5, 24 from the boss face, flat 15 long (from the tip), 4.5 across; lengths 20 (typical), 34, 40, 48 (Leison/Hanpose, https://baa.vn/document/17hs-series-hanpose-dong-co-buoc-2-pha-lai-6877-catalog1.pdf), 60 (typical).
  - 14 (MOONS p. 23): flange 35.3, bolts 26 (M3, 3 deep), pilot 22 x 2, shaft 5 x 24, flat 15, 4.5 across; lengths 27.3, 36, 55.5.
  - 23 (MOONS p. 43): flange 56.4, bolts 47.14, 4 x Ø5.0 through (the card's Novanta value), pilot 38.1 x 1.6, shaft 6.35, 20.6 long, flat 15, 5.8 across; lengths 39, 45, 55, 77, 112.
  - connector keep-out 16 wide x 11 tall x 7 proud, at the rear on −y (typical).
- **Coupler 5x8 helical:** Ø19 x 25, bores 5 and 8, 2 x M3 set screws per end (Handsontec https://handsontec.com/index.php/product/shaft-couplings/, Vortex-RC; typical); Misumi GSASL20-5-8 is Ø20 x 26 (noted). 5x5 and 6.35x8 the same envelope (typical). Set screws 4.5 from each end (typical).
- **T8 flange nut:** flange Ø22 x 3.5, 15 long, body Ø10, 4 x Ø3.5 on a 16 circle at 45deg (3dprintingusa https://3dprintingusa.com/products/t8-brass-lead-nut, BC Robotics https://bc-robotics.com/shop/t8-brass-nut/; typical).
- **Rods:** 8, 10, 12 (MYT's dr, https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0015.pdf).
- **LM..UU** (MYT p. 8 and p. 11; d, D, L, B, W, D1): LM8UU 8, 15, 24, 17.5, 1.1, 14.3; LM10UU 10, 19, 29, 22, 1.3, 18; LM12UU 12, 21, 30, 23, 1.3, 20; LM8LUU 8, 15, 45, 35, 1.1, 14.3; LM10LUU 10, 19, 55, 44, 1.3, 18; LM12LUU 12, 21, 57, 46, 1.3, 20.
- **SC..UU** (MYT p. 58; h, W, H, J, K, L, tap x depth, through): SC8UU 11, 34, 22, 24, 18, 30, M4 x 8, 3.4; SC10UU 13, 40, 26, 28, 21, 35, M5 x 12, 4.3; SC12UU 15, 42, 28, 30.5, 26, 36, M5 x 12, 4.3.
- **SH = SK** (MYT p. 66; h, W, H, T, C, B, S, J, A): SK8 20, 42, 32.8, 6, 32, 14, 5.5, M4, 21; SK10 the same; SK12 23, 42, 37.5, 6, 32, 14, 5.5, M4, 21.
- **MGN** (HIWIN, https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf): blocks (H, H1, N, W, B, C, L1, L, tap x depth) MGN9C 10, 2, 5.5, 20, 15, 10, 18.9, 28.9, M3 x 3; MGN9H … C 16, L1 29.9, L 39.9; MGN12C 13, 3, 7.5, 27, 20, 15, 21.7, 34.7, M3 x 3.5; MGN12H … C 20, L1 32.4, L 45.4. Rails (WR, HR, D, h, d, P, E, Emin, Emax): MGN9R 9, 6.5, 6.0, 3.5, 3.5, 20, 30, 5, 15; MGN12R 12, 8, 6.0, 4.5, 3.5, 25, 35, 5, 20.
- **Ball bearings** (NSK E126h, https://www.nsk.com/content/dam/nsk/common/catalogs/ctrgPdf/bearings/e126h.pdf; d, D, B, da min open/shielded, Da max open/shielded): 623 3, 10, 4, 4.2/4.3, 8.8/8.0; 624 4, 13, 5, 5.6/6.0, 11.4/11.3; 625 5, 16, 5, 7.0/7.5, 14.0/13.8; 626 6, 19, 6, 8.0/8.5, 17.0/16.5; 688 8, 16, 4 (5 shielded), 9.6/10.2, 14.4/14.2; 608 8, 22, 7, 10.0/10.5, 20.0/19.0. Flanged (D1, C): F623 11.5, 1; F624 15, 1; F625 18, 1; F626 22, 1.5; F688 18, 1; F608 25, 1.5. NTN 608 da max 12.2 (MROSupply quoting NTN).
- **Pillow blocks** (typical): KFL08 bore 8, 48 x 27 x 11, Ø5 (4.8 to 5) holes 36.5 apart (36 to 37) (Sigmanortec, Grobotronics); KP08 bore 8, 55 long, 29 high, 13 thick, Ø5 (4.8 to 5) holes 42 apart, axis 15 high (no source: check your part) (Motedis, Maker Store).
- **DIN 911 hex keys** (Böllhoff, https://eshop-cz.boellhoff.com/out/media/pdf/DIN_911_Stahl_10.9___en.pdf; s, e max, l1, l2): 1.5 1.68 45 14; 2 2.25 50 16; 2.5 2.82 56 18; 3 3.39 63 20; 4 4.53 70 25; 5 5.67 80 28; 6 6.81 90 32; 8 9.09 100 36. Keys by screw (DIN 912, Böllhoff https://eshop-cz.boellhoff.com/out/media/pdf/DIN_912_Stahl_8.8___en.pdf): M3 2.5, M4 3, M5 4, M6 5, M8 6; M2 1.5 and M2.5 2 (ISO 4762's table, not in the sheet read).
- **Screwdrivers** (typical): PH1 Wiha PicoFinish shaft Ø4, blade 60, handle Ø18 (Voltimum's listing; AutomationDirect's WT26110 sheet: 4.0, 60); PH2 Wiha SoftFinish shaft Ø6, handle Ø36 (search summary), blade 100 (typical).
- **Hand zone** Ø20 x 20 (typical); **finger zone** Ø(knob + 20) x 20 (typical).
- **ISO 4032 nuts** (catalog `Bolt.nut_af`/`nut_h`): M3 5.5/2.4, M4 7/3.2, M5 8/4.7, M6 10/5.2. M3 pocket 5.8 x 2.9.
- **Materials:** brass 8.5 g/cm³ (typical: free-cutting brass CW614N/C36000, 8.4 to 8.5), fr4 1.85 g/cm³ (typical: FR-4 1.8 to 1.9).

---
### Task 1: Bought-in data, the catalog, materials and `bad-part`

**Files:**
- Create: `src/aicad/parts/__init__.py`, `src/aicad/parts/data.py`, `tests/parts/__init__.py` (empty), `tests/parts/test_data.py`, `tests/parts/test_catalog.py`.
- Modify: `src/aicad/cards/nema_motor.py` (after `TAPPED_17` at :93 and `FLANGE_HOLE_23` at :99: the MOONS sources and six constants; no spec field yet: Task 3), `src/aicad/catalog/__init__.py` (`all_items()` before `lookup` at :582; `lookup`'s loop at :601 over it; `__all__` :628-635), `src/aicad/actions.py` (`catalog_item` :360-433: the bought-in branch), `src/aicad/replies.py` (`catalog_text` :469-511: the module, the call that places it, typical values, source; the "your own:" lines per kind after `CUSTOM_WOOD_SCREW` :457-464), `src/aicad/process.py` (`MATERIALS` :70-82: `brass`, `fr4`), `src/aicad/diagnostics.py` (`STOPPING`: `bad-part`, after `"bad-gear"` :97), `src/aicad/skills/__init__.py` (`_check_match_values` :410-424: kinds and names from `all_items()`), main spec §4.2 (a `bad-part` line after `bad-thread`'s, :510), `tests/test_meta.py:72-74` (`PURE` gains `"aicad.parts"`: the new pure layer).

**Interfaces:**
- *Consumes:* `aicad.cards._core.Source`, `Sourced`, `sourced`, `plain`; `aicad.catalog.Bearing`, `Bolt`, `M3`, `M4`, `M5`, `ITEMS`, `import_name`; `aicad.cards.nema_motor.face`, `FLANGE_17` ... `FLANGE_HOLE_23`; `aicad.core.units.Quantity`, `mm`, `require`, `value_text`; `aicad.errors.AicadError`, `caller_source`.
- *Produces:*
  - `aicad.parts.data.PartError` (code `bad-part`).
  - the spec classes (frozen dataclasses, `repr=False`, each with a `kind` ClassVar so a `Part` takes it as a param): `NemaSpec`, `CouplerSpec`, `LeadScrewSpec`, `FlangeNutSpec`, `RodSpec`, `LinearBearingSpec`, `ShaftSupportSpec`, `BearingBlockSpec`, `RailSpec`, `CarriageSpec`, `BallBearingSpec(Bearing)` (kind `"bearing"`), `PillowBlockSpec`, `HexKey`, `Screwdriver`; each `.values() -> dict[str, Quantity]`, `.sources() -> dict[str, str]`, `.source_text`, `.typical`, `.part` (the call that places it), `.import_name`, `.extra() -> dict`, `bought_in = True`.
  - lookups: `nema(size=17, length=None)`, `coupler(d1=5*mm, d2=8*mm, kind="helical")`, `lead_screw(designation="Tr8x2")`, `flange_nut(name="T8")`, `rod(d=8*mm)`, `linear_bearing(name="LM8UU")`, `shaft_support(name="SK8")`, `bearing_block(name="SC8UU")`, `rail(name="MGN12")`, `carriage(name="MGN12C")`, `ball_bearing(name="608")`, `pillow_block(name="KFL08")`, `hex_key(s)`, `key_for(screw)`, `screwdriver(tip)`; each refuses an unknown size with `bad-part` naming the sizes it has.
  - constants: `NEMA14`, `NEMA17`, `NEMA23`, `COUPLER_5X8`, `COUPLER_5X5`, `COUPLER_6_35X8`, `TR8X2`, `TR8X8`, `T8`, `ROD8`, `ROD10`, `ROD12`, `LM8UU`, `LM10UU`, `LM12UU`, `LM8LUU`, `LM10LUU`, `LM12LUU`, `SK8`, `SK10`, `SK12`, `SC8UU`, `SC10UU`, `SC12UU`, `MGN9`, `MGN12`, `MGN9C`, `MGN9H`, `MGN12C`, `MGN12H`, `B623` ... `B608`, `F623` ... `F608`, `KFL08`, `KP08`, `PH1`, `PH2`; `HAND_D = HAND_L = 20*mm` (typical), `FINGERS = 20*mm` (typical); `KEYS` (DIN 911 by key size), `ITEMS` (the catalog's bought-in items).
  - `aicad.cards.nema_motor`: `MOONS_17`, `MOONS_23` (`Source`), `SHAFT_L_17` (24), `FLAT_L_17` (15), `FLAT_17` (4.5), `SHAFT_L_23` (20.6), `FLAT_L_23` (15), `FLAT_23` (5.8).
  - `aicad.catalog.all_items() -> list`.
  - `MATERIALS["brass"] == 8.5`, `MATERIALS["fr4"] == 1.85`.

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_data.py`:

```python
"""aicad.parts' data (D1 Task 1, spec §1, §9 criterion 1): every bought-in dimension sourced or labelled typical,
the spec's pinned numbers, the lookups' refusals (bad-part, naming what exists). Pure: no geometry here."""
import pytest

from aicad import M3, M4, M5, mm
from aicad.cards import Sourced, nema_motor
from aicad.parts import data
from aicad.parts.data import PartError


def test_nema_17_is_the_drawings():
    """Spec §9.1: 42.3, 31, Ø22 x 2, a 5 x 24 shaft with a 15 x 4.5 flat, M3 4.5 deep."""
    m = data.nema(17)
    assert (m.flange, m.bolts, m.pilot, m.pilot_h, m.shaft, m.shaft_length, m.flat_length, m.flat, m.tapped) == (
        42.3 * mm, 31 * mm, 22 * mm, 2 * mm, 5 * mm, 24 * mm, 15 * mm, 4.5 * mm, 4.5 * mm)
    assert m.screw is M3 and m.length == 40 * mm and m.flange_hole is None
    assert [length.value for length in m.lengths] == [20, 34, 40, 48, 60]
    assert m.flange is nema_motor.FLANGE_17 and m.shaft_length is nema_motor.SHAFT_L_17  # one source of truth
    assert [(u.value, v.value) for u, v in m.pattern()] == [(-15.5, -15.5), (15.5, -15.5), (15.5, 15.5),
                                                           (-15.5, 15.5)]
    assert m.part == "Nema(17, length=40*mm)" and m.name == "NEMA17"


def test_nema_14_and_23():
    m14, m23 = data.nema(14), data.nema(23)
    assert (m14.flange, m14.bolts, m14.tapped, m14.pilot, m14.length) == (35.3 * mm, 26 * mm, 3 * mm, 22 * mm, 36 * mm)
    assert (m23.flange, m23.bolts, m23.flange_hole, m23.pilot, m23.pilot_h, m23.shaft, m23.shaft_length,
            m23.flat) == (56.4 * mm, 47.14 * mm, 5 * mm, 38.1 * mm, 1.6 * mm, 6.35 * mm, 20.6 * mm, 5.8 * mm)
    assert m23.tapped is None and m23.screw is M5 and m23.length == 55 * mm
    assert data.nema(17, length=48 * mm).length == 48 * mm


def test_typical_lengths_and_the_connector_say_so():
    lengths = {length.value: length.typical for length in data.nema(17).lengths}
    assert lengths == {20: True, 34: False, 40: False, 48: False, 60: True}
    assert all(c.typical for c in data.nema(17).connector)


@pytest.mark.parametrize("call, words", [
    (lambda: data.nema(11), "NEMA 14, 17 and 23"),
    (lambda: data.nema(17, length=38 * mm), "20, 34, 40, 48, 60mm"),
    (lambda: data.linear_bearing("LM9UU"), "LM8UU, LM10UU, LM12UU, LM8LUU, LM10LUU, LM12LUU"),
    (lambda: data.ball_bearing("609"), "623, 624, 625, 626, 688, 608"),
    (lambda: data.coupler(5 * mm, 8 * mm, kind="jaw"), "helical"),
    (lambda: data.rod(6 * mm), "8, 10, 12mm"),
    (lambda: data.hex_key(7), "1.5, 2, 2.5, 3, 4, 5, 6, 8"),
    (lambda: data.rail("MGN15"), "MGN9, MGN12"),
])
def test_an_unknown_size_is_bad_part_naming_the_sizes(call, words):
    with pytest.raises(PartError) as exc:
        call()
    assert exc.value.code == "bad-part" and words in exc.value.message, exc.value.message


def test_lm8uu():
    """Spec §9.1: 8 x 15 x 24, groove pitch 17.5."""
    b = data.LM8UU
    assert (b.bore, b.od, b.length, b.groove_pitch, b.groove_w, b.groove_d) == (
        8 * mm, 15 * mm, 24 * mm, 17.5 * mm, 1.1 * mm, 14.3 * mm)
    assert [round(g.value, 6) for g in b.grooves()] == [3.25, 20.75]
    assert data.linear_bearing("LM8UU") is b and not b.typical
    assert "MYT" in b.source_text and "https://in.c.misumi-ec.com" in b.source_text


def test_the_608_shoulders():
    """Spec §9.1: the 608 shoulder minimum of 10.0 (NSK, open); the housing's at most 20.0."""
    b = data.ball_bearing("608")
    assert (b.bore, b.od, b.width) == (8 * mm, 22 * mm, 7 * mm)
    assert (b.shaft_shoulder, b.housing_shoulder) == (10 * mm, 20 * mm)
    assert (b.shaft_shoulder_shielded, b.housing_shoulder_shielded, b.shaft_shoulder_max) == (
        10.5 * mm, 19 * mm, 12.2 * mm)
    f = data.ball_bearing("F608")
    assert (f.flange_d, f.flange_w) == (25 * mm, 1.5 * mm)
    from aicad import Bearing, fit
    assert isinstance(b, Bearing) and b.kind == "bearing" and fit(b, "press") == 21.9 * mm


def test_din_911_keys():
    """Spec §9.1: DIN 911 2.5mm key: 56/18."""
    k = data.hex_key(2.5)
    assert (k.s, k.e, k.l1, k.l2) == (2.5 * mm, 2.82 * mm, 56 * mm, 18 * mm)
    assert data.key_for(M3) is k and data.key_for(M4).s == 3 * mm and data.key_for(M5).s == 4 * mm
    assert "Böllhoff" in k.source_text and not k.typical
    assert data.screwdriver("PH1").shaft_d == 4 * mm and data.screwdriver("PH1").handle_d == 18 * mm
    assert data.screwdriver("PH1").typical and data.HAND_D == 20 * mm


def test_vendor_values_are_typical_never_standard():
    for item in (data.T8, data.COUPLER_5X8, data.KFL08, data.KP08, data.TR8X8):
        assert item.typical, item
        assert all(not isinstance(v, Sourced) or v.source.kind == "typical" for v in item.values().values()), item
    assert data.T8.pattern()[0][0].value == pytest.approx(5.656854, abs=1e-6)  # 4 holes on a 16mm circle at 45deg
    assert data.KFL08.hole_pitch.tolerance == (36 * mm, 37 * mm)


def test_lead_screws():
    s = data.lead_screw("Tr8x2")
    assert (s.d, s.pitch, s.starts, s.lead) == (8 * mm, 2 * mm, 1, 2 * mm) and s.thread.designation == "Tr8x2"
    t = data.lead_screw("Tr8x8(P2)")
    assert (t.pitch, t.starts, t.lead) == (2 * mm, 4, 8 * mm) and t.typical
    assert data.lead_screw("Tr10x2").lead == 2 * mm and not data.lead_screw("Tr10x2").typical


def test_every_item_is_sourced():
    for item in data.ITEMS:
        values = item.values()
        assert values, item
        for name, value in values.items():
            assert isinstance(value, Sourced), (item, name)
            assert value.source.url or value.source.kind == "typical", (item, name)
```

`tests/parts/test_catalog.py`:

```python
"""The catalog finds the bought-in parts (D1 Task 1, spec §1, §9 criterion 3), says how to place each and where its
numbers come from, and prints a "your own:" line for every kind."""
import pytest

from aicad.catalog import lookup
from aicad.cli import main
from aicad.process import MATERIALS


@pytest.mark.parametrize("query, name", [("lm8uu", "LM8UU"), ("LM8UU", "LM8UU"), ("t8", "T8"), ("tr8", "Tr8x2"),
                                         ("lead screw", "Tr8x2"), ("rod", "ROD8"), ("coupler", "COUPLER_5X8"),
                                         ("608", "608"), ("mgn12", "MGN12C"), ("flange", "T8"), ("nema 17", "NEMA17"),
                                         ("sk8", "SK8"), ("sc8uu", "SC8UU"), ("kfl08", "KFL08"), ("hex key", "KEY2.5")])
def test_the_probes_queries_find_the_part(query, name):
    assert name in [item.name for item in lookup(query)], [item.name for item in lookup(query)]


def test_aicad_catalog_lm8uu_says_how_to_place_it(capsys):
    """Spec §9.3: `aicad catalog lm8uu` finds the part."""
    assert main(["catalog", "lm8uu"]) == 0
    out = capsys.readouterr().out
    line = next(line for line in out.splitlines() if line.startswith("linear_bearing LM8UU"))
    assert "(from aicad.parts import LM8UU)" in line and 'place it: LinearBearing("LM8UU")' in line
    assert "od=15mm" in line and "groove_pitch=17.5mm" in line and "source MYT" in line
    assert 'your own: LinearBearingSpec(name="LMK8UU"' in out


def test_a_typical_part_says_so(capsys):
    assert main(["catalog", "t8"]) == 0
    line = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("flange_nut T8"))
    assert "typical values: check your part" in line


@pytest.mark.parametrize("query, kind", [("608", "bearing"), ("rod", "rod"), ("nema 17", "motor"),
                                         ("coupler", "coupler"), ("mgn12", "rail"), ("kfl08", "pillow_block")])
def test_every_kind_has_a_your_own_line(capsys, query, kind):
    assert main(["catalog", query]) == 0
    assert any(line.startswith("your own: ") for line in capsys.readouterr().out.splitlines()), kind


def test_brass_and_fr4_are_built_in():
    assert MATERIALS["brass"] == 8.5 and MATERIALS["fr4"] == 1.85 and MATERIALS["steel"] == 7.85
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/parts/test_data.py tests/parts/test_catalog.py -q` gives `ModuleNotFoundError: No module named 'aicad.parts'`.

- [ ] **Step 3: The card's new constants.** In `src/aicad/cards/nema_motor.py`, after the `E_PLATE` source (:83-84):

```python
_MOONS_URL = "https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf"
MOONS_17 = Source("MOONS' hybrid stepper motors catalog", "p. 37, MS17HD dimensional drawing", "maker",
                  url=_MOONS_URL, note="the shaft from the boss face, the D-cut from its tip (D1 research)")
MOONS_23 = Source("MOONS' hybrid stepper motors catalog", "p. 43, ML23HS dimensional drawing", "maker",
                  url=_MOONS_URL)
```

and after `FLANGE_HOLE_23` (:99):

```python
SHAFT_L_17 = sourced(24.0 * mm, MOONS_17)       # from the boss face, +/- 0.5; Leison/Hanpose 24 too
FLAT_L_17 = sourced(15.0 * mm, MOONS_17)        # the D-cut, from the shaft's tip: 15mm, not the 20mm often assumed
FLAT_17 = sourced(4.5 * mm, MOONS_17)           # across the flat, +/- 0.1 (the flat 0.5 deep)
SHAFT_L_23 = sourced(20.6 * mm, MOONS_23)       # +/- 0.5
FLAT_L_23 = sourced(15.0 * mm, MOONS_23)
FLAT_23 = sourced(5.8 * mm, MOONS_23)           # +/- 0.1, on the 6.35mm shaft
```

- [ ] **Step 4: The data.** `src/aicad/parts/data.py`:

```python
"""Bought-in parts' data (D1 spec §1): motors, couplers, lead screws and their nuts, rods, linear bearings and their
housings, miniature rails, ball bearings, pillow blocks, and the tools that reach their screws (DIN 911 hex keys,
screwdrivers). Every dimension is a `Sourced` value (the cards' type: a `Quantity` with its `Source`), so each cites
its drawing or standard; a value from a vendor listing or a search summary sits on a `typical` source and says
"typical, check your part". The NEMA 17 and 23 faces are the `nema_motor` card's own constants, so the card and
`aicad.parts.Nema` never disagree. A size the tables lack is `bad-part`, naming the sizes they have.

The numbers come from docs/superpowers/research/research_notes/Design know-how for printed mechanisms/
bought_in_parts.md (retrieved 2026-10-10), each source's URL below.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
import re
from dataclasses import dataclass, field, fields
from typing import ClassVar

from aicad.cards._core import Source, Sourced, sourced
from aicad.catalog import M3, M4, M5, Bearing, Bolt
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import AicadError, caller_source


class PartError(AicadError):
    """A bought-in part with an unknown size or variant (D1 spec §7), naming the sizes that exist."""

    code = "bad-part"


# --- sources --------------------------------------------------------------------------------------------------------

_MOONS = "https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf"
MOONS_14 = Source("MOONS' hybrid stepper motors catalog", "p. 23, MS14HS dimensional drawing", "maker", url=_MOONS)
MOONS_LENGTHS = Source("MOONS' hybrid stepper motors catalog", "the body lengths (max) of each frame", "maker",
                       url=_MOONS)
LEISON = Source("Leison/Hanpose 17HS series catalog", "p. 1, the 17HS2xxx/3xxx/4xxx/8xxx body lengths", "maker",
                url="https://baa.vn/document/17hs-series-hanpose-dong-co-buoc-2-pha-lai-6877-catalog1.pdf")
NEMA_TYPICAL = Source("typical NEMA 17 body lengths", "a 20mm 'pancake' and a 60mm motor", "typical",
                      note="no primary drawing read gives them (Stepperonline's pages are blocked); MOONS' longest "
                           "NEMA 17 is 62.8mm max")
CONNECTOR_TYPICAL = Source("the connector's keep-out", "16 wide x 11 tall x 7 proud at the rear", "typical",
                           note="the D1 research's reading of MOONS' 7/11/16mm callouts (p. 37)")
COUPLER_VENDORS = Source("5x8mm aluminium helical couplers (vendor listings)", "Ø19 x 25mm, 2 x M3 set screws a "
                         "bore", "typical", url="https://handsontec.com/index.php/product/shaft-couplings/",
                         note="Vortex-RC the same; Misumi's GSASL20-5-8 slit coupling is Ø20 x 26mm")
SET_SCREW_TYPICAL = Source("a coupler's set screws", "about 4.5mm from each end", "typical",
                           note="no dimensioned source; the research's estimate")
ISO_2904 = Source("ISO 2904 trapezoidal threads", "a designation's major diameter and pitch", "standard",
                  url="https://accu-components.com/us/metric-trapezoidal-ring-thread-gauges/824967-JBO-RG-501198-CALIB",
                  note="only Tr8x1.5 is in ISO 2904's preferred series; Tr8x2 takes its form")
MULTI_START = Source("multi-start T8 lead screws (vendor listings)", "Tr8x8(P2): 4 starts, lead 8mm", "typical",
                     url="https://3dprintingusa.com/products/t8-brass-lead-nut")
T8_VENDORS = Source("T8 brass flange nuts (vendor listings)", "flange Ø22 x 3.5mm, 15mm long, body Ø10, 4 x Ø3.5 on "
                    "a 16mm circle", "typical", url="https://bc-robotics.com/shop/t8-brass-nut/",
                    note="3dprintingusa and makerstore the same; no maker drawing reached")
MYT_LM = Source("MYT linear bushings, metric LM series", "p. 8 (LM..UU)", "maker",
                url="https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0015.pdf")
MYT_LML = Source("MYT linear bushings, metric LM..L series", "p. 11 (LM..LUU)", "maker",
                 url="https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0018.pdf")
MYT_SC = Source("MYT linear motion ball slide unit SC", "p. 58", "maker",
                url="https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0065.pdf")
MYT_SH = Source("MYT slide support SH (the generic SK)", "p. 66", "maker",
                url="https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0073.pdf")
HIWIN = Source("HIWIN MGN/MGW catalog (GW-11-5-EN-2207-K)", "tables 3.79 and 3.81", "maker",
               url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf")
NSK = Source("NSK miniature ball bearings (E126h)", "the abutment and fillet dimensions", "maker",
             url="https://www.nsk.com/content/dam/nsk/common/catalogs/ctrgPdf/bearings/e126h.pdf")
NTN = Source("NTN 608 (MROSupply's listing quoting NTN)", "da max 12.2mm", "public",
             url="https://www.mrosupply.com/products/280159/as-markdown/")
KFL_VENDORS = Source("KFL08 flange bearings (vendor listings)", "bore 8, about 48 x 27 x 11mm, Ø5 holes 36 to 37mm "
                     "apart", "typical", url="https://grobotronics.com/pillow-block-flanged-8mm-kfl08.html?sl=en",
                     note="Sigmanortec 36mm, Grobotronics 37mm; holes 4.8 to 5mm")
KP_VENDORS = Source("KP08 pillow blocks (vendor listings)", "bore 8, 55mm long, 29mm high, Ø5 holes 42mm apart",
                    "typical", url="https://www.motedis.com/en/Pillow-blocks-8mm-KP08",
                    note="the axis height has no source: 15mm, check your part")
DIN_911 = Source("DIN 911 hex keys (Böllhoff's data sheet)", "s, e max, l1, l2", "standard",
                 url="https://eshop-cz.boellhoff.com/out/media/pdf/DIN_911_Stahl_10.9___en.pdf")
DIN_912 = Source("DIN 912 socket head cap screws (Böllhoff's data sheet)", "the key size s per thread", "standard",
                 url="https://eshop-cz.boellhoff.com/out/media/pdf/DIN_912_Stahl_8.8___en.pdf",
                 note="M2 1.5mm and M2.5 2mm from ISO 4762's table, not in the sheet read")
WIHA_PH1 = Source("Wiha PicoFinish PH1 (261P series, Voltimum's listing)", "shaft Ø4, blade 60, handle Ø18",
                  "typical", url="https://cdn.automationdirect.com/static/specs/cutsheet/WT26110_cutsheet.pdf",
                  note="AutomationDirect's WT26110 sheet confirms 4.0 x 60mm")
WIHA_PH2 = Source("Wiha SoftFinish PH2", "shaft Ø6, handle Ø36 (search summary); blade 100mm", "typical",
                  url="https://aimsindustrial.com.au/products/wiha-softfinish-phillips-screwdriver")
HAND_TYPICAL = Source("the hand turning a key or a driver", "a Ø20 x 20mm zone beyond its shaft", "typical",
                      note="the D1 spec's Ø20mm; no source on tool-swing room: the reach check is conservative")


def _s(values, source: Source) -> tuple:
    """`values` (mm) as `Sourced` lengths on `source`."""
    return tuple(sourced(v * mm, source) for v in values)


def _sizes(values) -> str:
    return ", ".join(f"{v:g}" for v in values)


def _source_text(value: Sourced) -> str:
    text = str(value.source) + (f" ({value.source.url})" if value.source.url else "")
    return ("typical, check your part: " + text) if value.typical else text


class _BoughtIn:
    """What every bought-in spec has: its values with their sources, how to place it, its catalog words."""

    bought_in: ClassVar[bool] = True
    aliases: ClassVar[tuple[str, ...]] = ()
    words: ClassVar[tuple[str, ...]] = ()

    def values(self) -> dict[str, Quantity]:
        """Its dimensions by field name, in field order (a `Sourced` value each in the tables)."""
        out = {}
        for f in fields(self):
            value = getattr(self, f.name)
            if isinstance(value, Quantity):
                out[f.name] = value
        return out

    def sources(self) -> dict[str, str]:
        """Each dimension's source as text; a user's plain value its item's `source`."""
        own = getattr(self, "source", "") or "your own (no source given)"
        return {k: _source_text(v) if isinstance(v, Sourced) else own for k, v in self.values().items()}

    @property
    def source_text(self) -> str:
        return "; ".join(dict.fromkeys(self.sources().values()))

    @property
    def typical(self) -> bool:
        return any(isinstance(v, Sourced) and v.typical for v in self.values().values())

    @property
    def import_name(self) -> str | None:
        """The name `from aicad.parts import ...` takes for this very item, or None."""
        return next((k for k, v in globals().items() if v is self and k.isupper()), None)

    def extra(self) -> dict:
        """More to show in the catalog than its dimensions (a motor's lengths)."""
        return {}

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name})"


def _refuse(what: str, given, have: str, own: str):
    raise PartError(f"{what} {value_text(given)}: aicad.parts has {have}; a part of your own is {own}",
                    source=caller_source())


# --- motors ---------------------------------------------------------------------------------------------------------

@dataclass(frozen=True, repr=False)
class NemaSpec(_BoughtIn):
    """A NEMA hybrid stepper motor: its face (`flange` square at most, the `pilot` boss `pilot_h` proud, four `screw`s
    on a `bolts` square, `tapped` deep into the motor, or through `flange_hole`s on NEMA 23), its `shaft`
    (`shaft_length` from the boss face, a D-flat `flat` across over its last `flat_length`), its body `length` (one of
    `lengths`) and a `connector` keep-out (width, height, proud)."""

    kind: ClassVar[str] = "motor"
    aliases: ClassVar[tuple[str, ...]] = ("motor", "stepper", "stepper motor", "nema", "nema motor")

    size: int
    length: Quantity
    lengths: tuple
    flange: Quantity
    bolts: Quantity
    pilot: Quantity
    pilot_h: Quantity
    shaft: Quantity
    shaft_length: Quantity
    flat_length: Quantity
    flat: Quantity
    tapped: Quantity | None
    flange_hole: Quantity | None
    screw: Bolt
    connector: tuple
    source: str = field(default="", compare=False)

    @property
    def name(self) -> str:
        return f"NEMA{self.size}"

    @property
    def words(self) -> tuple[str, ...]:
        return (str(self.size), f"nema{self.size}")

    @property
    def part(self) -> str:
        return f"Nema({self.size}, length={self.length.value:g}*mm)"

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The four screws' centres about the shaft's axis, counter-clockwise from (-u, -v), for `Holes(at=)`."""
        h = Quantity(self.bolts.value / 2, "length")
        return [(-h, -h), (h, -h), (h, h), (-h, h)]

    def extra(self) -> dict:
        return {"lengths": "/".join(f"{x.value:g}" for x in self.lengths) + "mm"}


FLANGE_14, BOLTS_14, TAPPED_14, PILOT_14, PILOT_H_14, SHAFT_14, SHAFT_L_14, FLAT_L_14, FLAT_14 = _s(
    (35.3, 26, 3, 22, 2, 5, 24, 15, 4.5), MOONS_14)
CONNECTOR = _s((16, 11, 7), CONNECTOR_TYPICAL)
_LENGTHS = {
    14: _s((27.3, 36, 55.5), MOONS_LENGTHS),
    17: (sourced(20 * mm, NEMA_TYPICAL), *_s((34, 40, 48), LEISON), sourced(60 * mm, NEMA_TYPICAL)),
    23: _s((39, 45, 55, 77, 112), MOONS_LENGTHS),
}
_DEFAULT_LENGTH = {14: 36, 17: 40, 23: 55}


def nema(size: int = 17, length: Quantity | None = None) -> NemaSpec:
    """A NEMA 14, 17 or 23 stepper of body `length` (one of the drawings' families; default 36, 40 and 55mm)."""
    from aicad.cards import nema_motor as card  # the card's own values: NEMA 17 and 23's face and shaft

    n = size if isinstance(size, int) and not isinstance(size, bool) else None
    if n not in _LENGTHS:
        _refuse("Nema size", size, "NEMA 14, 17 and 23 (Nema(17))", "a NemaSpec(...) of your own: Nema(spec=...)")
    lengths = _LENGTHS[n]
    want = _DEFAULT_LENGTH[n] if length is None else require(length, "length", "Nema length", caller_source()).value
    chosen = next((x for x in lengths if abs(x.value - want) < 1e-6), None)
    if chosen is None:
        _refuse(f"Nema({n}) length", length, f"the body lengths {_sizes(x.value for x in lengths)}mm",
                f"Nema(spec=dataclasses.replace(parts.nema({n}), length={want:g}*mm, source=\"your motor's drawing\"))")
    if n == 14:
        return NemaSpec(14, chosen, lengths, FLANGE_14, BOLTS_14, PILOT_14, PILOT_H_14, SHAFT_14, SHAFT_L_14, FLAT_L_14,
                        FLAT_14, TAPPED_14, None, M3, CONNECTOR)
    face = card.face(n)
    if n == 17:
        return NemaSpec(17, chosen, lengths, face.flange, face.bolts, face.pilot, face.pilot_h, face.shaft,
                        card.SHAFT_L_17, card.FLAT_L_17, card.FLAT_17, face.tapped, None, M3, CONNECTOR)
    return NemaSpec(23, chosen, lengths, face.flange, face.bolts, face.pilot, face.pilot_h, face.shaft,
                    card.SHAFT_L_23, card.FLAT_L_23, card.FLAT_23, None, face.flange_hole, M5, CONNECTOR)


@dataclass(frozen=True, repr=False)
class CouplerSpec(_BoughtIn):
    """A shaft coupler joining a `d1` and a `d2` shaft: `od` x `length`, its `set_screw`s `set_from_end` from each
    end. `style` "helical" (the only one with data)."""

    kind: ClassVar[str] = "coupler"
    aliases: ClassVar[tuple[str, ...]] = ("coupler", "coupling", "shaft coupler", "flexible coupler", "helical coupler")

    name: str
    d1: Quantity
    d2: Quantity
    od: Quantity
    length: Quantity
    set_from_end: Quantity
    style: str = "helical"
    set_screw: Bolt = M3
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f"Coupler({self.d1.value:g}*mm, {self.d2.value:g}*mm)"


def _coupler(d1: float, d2: float) -> CouplerSpec:
    name = "COUPLER_" + f"{d1:g}X{d2:g}".replace(".", "_")
    return CouplerSpec(name, *_s((d1, d2), COUPLER_VENDORS), *_s((19, 25), COUPLER_VENDORS),
                       sourced(4.5 * mm, SET_SCREW_TYPICAL))


COUPLER_5X8, COUPLER_5X5, COUPLER_6_35X8 = _coupler(5, 8), _coupler(5, 5), _coupler(6.35, 8)
COUPLERS = (COUPLER_5X8, COUPLER_5X5, COUPLER_6_35X8)


def coupler(d1: Quantity = 5 * mm, d2: Quantity = 8 * mm, kind: str = "helical") -> CouplerSpec:
    """The helical coupler joining a `d1` and a `d2` shaft (either order)."""
    if kind != "helical":
        _refuse("Coupler kind", kind, "helical couplers only (no sourced data for jaw or Oldham couplers; print an "
                "Oldham coupler)", "a CouplerSpec(...) of your own: Coupler(spec=...)")
    a = require(d1, "length", "Coupler d1", caller_source()).value
    b = require(d2, "length", "Coupler d2", caller_source()).value
    found = next((c for c in COUPLERS if {round(c.d1.value, 6), round(c.d2.value, 6)} == {round(a, 6), round(b, 6)}),
                 None)
    if found is None:
        _refuse("Coupler bores", f"{a:g}x{b:g}mm", "5x8, 5x5 and 6.35x8mm", "a CouplerSpec(...) of your own")
    return found


# --- lead screws and their nuts --------------------------------------------------------------------------------------

_LEAD = re.compile(r"Tr\s*(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)(?:\s*\(\s*P\s*(\d+(?:\.\d+)?)\s*\))?")


@dataclass(frozen=True, repr=False)
class LeadScrewSpec(_BoughtIn):
    """A trapezoidal lead screw: `d` major diameter, `pitch`, `starts`; its `lead` is pitch x starts, its `thread`
    `thread.trapezoidal`'s form. `name` is the designation (`Tr8x2`, or `Tr8x8(P2)` for four starts)."""

    kind: ClassVar[str] = "lead_screw"
    aliases: ClassVar[tuple[str, ...]] = ("lead screw", "leadscrew", "trapezoidal", "acme")

    name: str
    d: Quantity
    pitch: Quantity
    starts: int = 1
    source: str = field(default="", compare=False)

    @property
    def lead(self) -> Quantity:
        return Quantity(self.pitch.value * self.starts, "length")

    @property
    def thread(self):
        from aicad.thread.spec import trapezoidal

        return trapezoidal(f"Tr{self.d.value:g}x{self.pitch.value:g}")

    @property
    def part(self) -> str:
        return f'LeadScrew("{self.name}", length=...)'


def lead_screw(designation: str = "Tr8x2") -> LeadScrewSpec:
    """A lead screw by its designation: `"Tr8x2"` (one start, ISO 2904's form) or `"Tr8x8(P2)"` (lead 8, pitch 2:
    four starts, the vendors' common T8)."""
    m = _LEAD.fullmatch(designation.strip()) if isinstance(designation, str) else None
    if m is None:
        _refuse("LeadScrew designation", designation, 'designations like "Tr8x2" or "Tr8x8(P2)" (diameter x lead, '
                "(P pitch) for several starts)", 'LeadScrew("Tr10x3")')
    d, lead, pitch = float(m.group(1)), float(m.group(2)), float(m.group(3) or m.group(2))
    starts = round(lead / pitch)
    if starts < 1 or abs(starts * pitch - lead) > 1e-9 or not 0 < pitch < d / 2:
        _refuse("LeadScrew designation", designation, "a lead that is a whole number of pitches, the pitch under "
                "half the diameter", 'LeadScrew("Tr8x8(P2)")')
    source = ISO_2904 if starts == 1 else MULTI_START
    name = f"Tr{d:g}x{lead:g}" + (f"(P{pitch:g})" if starts > 1 else "")
    return LeadScrewSpec(name, sourced(d * mm, source), sourced(pitch * mm, source), starts)


TR8X2, TR8X8 = lead_screw("Tr8x2"), lead_screw("Tr8x8(P2)")


@dataclass(frozen=True, repr=False)
class FlangeNutSpec(_BoughtIn):
    """A lead screw's flange nut: for a `thread_d` screw, a `flange_d` x `flange_t` flange, `length` overall, the
    `body_d` body rising from the flange, `holes` x `hole_d` on a `pcd` circle (the first at 45deg)."""

    kind: ClassVar[str] = "flange_nut"
    aliases: ClassVar[tuple[str, ...]] = ("flange nut", "lead screw nut", "lead nut", "brass nut", "t8 nut")

    name: str
    thread_d: Quantity
    flange_d: Quantity
    flange_t: Quantity
    length: Quantity
    body_d: Quantity
    hole_d: Quantity
    pcd: Quantity
    holes: int = 4
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'FlangeNut("{self.name}")'

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The holes' centres about the nut's axis, from 45deg counter-clockwise, for `Holes(at=)`."""
        r = self.pcd.value / 2
        return [(Quantity(round(r * math.cos(a), 9), "length"), Quantity(round(r * math.sin(a), 9), "length"))
                for a in (math.radians(45 + 360 * k / self.holes) for k in range(self.holes))]


T8 = FlangeNutSpec("T8", *_s((8, 22, 3.5, 15, 10, 3.5, 16), T8_VENDORS))
FLANGE_NUTS = {"T8": T8}


def flange_nut(name: str = "T8") -> FlangeNutSpec:
    if name not in FLANGE_NUTS:
        _refuse("FlangeNut", name, ", ".join(FLANGE_NUTS), "a FlangeNutSpec(...) of your own: FlangeNut(spec=...)")
    return FLANGE_NUTS[name]


# --- linear motion ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True, repr=False)
class RodSpec(_BoughtIn):
    """A hardened guide rod of diameter `d`."""

    kind: ClassVar[str] = "rod"
    aliases: ClassVar[tuple[str, ...]] = ("rod", "guide rod", "linear rod", "linear shaft", "smooth rod")

    name: str
    d: Quantity
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f"Rod({self.d.value:g}*mm, length=...)"


ROD8, ROD10, ROD12 = (RodSpec(f"ROD{d}", sourced(d * mm, MYT_LM)) for d in (8, 10, 12))
RODS = (ROD8, ROD10, ROD12)


def rod(d: Quantity = 8 * mm) -> RodSpec:
    v = require(d, "length", "Rod d", caller_source()).value
    found = next((r for r in RODS if abs(r.d.value - v) < 1e-6), None)
    if found is None:
        _refuse("Rod d", d, "8, 10, 12mm (the LM bearings' rods)", 'RodSpec(name="ROD6", d=6*mm, source="...")')
    return found


@dataclass(frozen=True, repr=False)
class LinearBearingSpec(_BoughtIn):
    """A recirculating-ball linear bushing: `bore` (its rod) x `od` x `length`, two retaining-ring grooves
    `groove_pitch` apart (centre to centre, about its middle), `groove_w` wide, `groove_d` at their bottom."""

    kind: ClassVar[str] = "linear_bearing"
    aliases: ClassVar[tuple[str, ...]] = ("linear bearing", "linear bushing", "ball bushing", "lmuu")

    name: str
    bore: Quantity
    od: Quantity
    length: Quantity
    groove_pitch: Quantity
    groove_w: Quantity
    groove_d: Quantity
    source: str = field(default="", compare=False)

    @property
    def width(self) -> Quantity:  # as a ball `Bearing`'s, so a bore's depth reads either
        return self.length

    @property
    def part(self) -> str:
        return f'LinearBearing("{self.name}")'

    def grooves(self) -> tuple[Quantity, Quantity]:
        """The grooves' centres from the end face at z = 0."""
        mid, half = self.length.value / 2, self.groove_pitch.value / 2
        return Quantity(mid - half, "length"), Quantity(mid + half, "length")


_LM = {  # d, D, L, B, W, D1 (MYT; B centre to centre, Decision 9)
    "LM8UU": ((8, 15, 24, 17.5, 1.1, 14.3), MYT_LM), "LM10UU": ((10, 19, 29, 22, 1.3, 18), MYT_LM),
    "LM12UU": ((12, 21, 30, 23, 1.3, 20), MYT_LM), "LM8LUU": ((8, 15, 45, 35, 1.1, 14.3), MYT_LML),
    "LM10LUU": ((10, 19, 55, 44, 1.3, 18), MYT_LML), "LM12LUU": ((12, 21, 57, 46, 1.3, 20), MYT_LML),
}
LINEAR_BEARINGS = {name: LinearBearingSpec(name, *_s(v, src)) for name, (v, src) in _LM.items()}
LM8UU, LM10UU, LM12UU, LM8LUU, LM10LUU, LM12LUU = LINEAR_BEARINGS.values()


def linear_bearing(name: str = "LM8UU") -> LinearBearingSpec:
    if name not in LINEAR_BEARINGS:
        _refuse("LinearBearing", name, ", ".join(LINEAR_BEARINGS) + " (the LM series: 15mm outside for 8mm; the "
                "European LME series differs)", 'LinearBearingSpec(name="LMK8UU", bore=8*mm, od=15*mm, length=24*mm, '
                'groove_pitch=17.5*mm, groove_w=1.1*mm, groove_d=14.3*mm, source="...")')
    return LINEAR_BEARINGS[name]


@dataclass(frozen=True, repr=False)
class ShaftSupportSpec(_BoughtIn):
    """A rod's end support (SK, MYT's SH): the rod's axis `axis_h` over the base; `width` x `thickness` (along the
    rod) base `base_t` thick, a `block_w` upright `height` tall; two `hole_d` holes `hole_pitch` apart; an M4 clamp."""

    kind: ClassVar[str] = "shaft_support"
    aliases: ClassVar[tuple[str, ...]] = ("shaft support", "rod support", "rod end support", "sk", "sh")

    name: str
    shaft: Quantity
    axis_h: Quantity
    width: Quantity
    height: Quantity
    base_t: Quantity
    hole_pitch: Quantity
    thickness: Quantity
    hole_d: Quantity
    block_w: Quantity
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'ShaftSupport("{self.name}")'


_SH = {"SK8": (8, 20, 42, 32.8, 6, 32, 14, 5.5, 21), "SK10": (10, 20, 42, 32.8, 6, 32, 14, 5.5, 21),
       "SK12": (12, 23, 42, 37.5, 6, 32, 14, 5.5, 21)}
SHAFT_SUPPORTS = {n: ShaftSupportSpec(n, *_s(v, MYT_SH)) for n, v in _SH.items()}
SK8, SK10, SK12 = SHAFT_SUPPORTS.values()


def shaft_support(name: str = "SK8") -> ShaftSupportSpec:
    if name not in SHAFT_SUPPORTS:
        _refuse("ShaftSupport", name, ", ".join(SHAFT_SUPPORTS), "a ShaftSupportSpec(...) of your own")
    return SHAFT_SUPPORTS[name]


@dataclass(frozen=True, repr=False)
class BearingBlockSpec(_BoughtIn):
    """A linear bearing's housing (SC..UU): `width` x `length` (along the rod) x `height`, the rod's axis `axis_h`
    over its base; four `tap` holes `tap_depth` deep in its top at `pitch_across` x `pitch_along`, `hole_d` through."""

    kind: ClassVar[str] = "bearing_block"
    aliases: ClassVar[tuple[str, ...]] = ("bearing block", "linear bearing block", "pillow linear", "scs", "sc")

    name: str
    shaft: Quantity
    axis_h: Quantity
    width: Quantity
    height: Quantity
    pitch_across: Quantity
    pitch_along: Quantity
    length: Quantity
    tap_depth: Quantity
    hole_d: Quantity
    tap: Bolt = M4
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'BearingBlock("{self.name}")'


_SC = {"SC8UU": ((8, 11, 34, 22, 24, 18, 30, 8, 3.4), M4), "SC10UU": ((10, 13, 40, 26, 28, 21, 35, 12, 4.3), M5),
       "SC12UU": ((12, 15, 42, 28, 30.5, 26, 36, 12, 4.3), M5)}
BEARING_BLOCKS = {n: BearingBlockSpec(n, *_s(v, MYT_SC), tap) for n, (v, tap) in _SC.items()}
SC8UU, SC10UU, SC12UU = BEARING_BLOCKS.values()


def bearing_block(name: str = "SC8UU") -> BearingBlockSpec:
    if name not in BEARING_BLOCKS:
        _refuse("BearingBlock", name, ", ".join(BEARING_BLOCKS) + " (SCS8UU is SC8UU)",
                "a BearingBlockSpec(...) of your own")
    return BEARING_BLOCKS[name]


@dataclass(frozen=True, repr=False)
class RailSpec(_BoughtIn):
    """A miniature linear rail: `width` x `height`; `hole_d` holes, counterbored `cbore_d` x `cbore_h`, `pitch`
    apart, the first `end` from an end in the maker's standard (`end_min` to `end_max` allowed)."""

    kind: ClassVar[str] = "rail"
    aliases: ClassVar[tuple[str, ...]] = ("rail", "linear rail", "linear guide", "mgn")

    name: str
    width: Quantity
    height: Quantity
    cbore_d: Quantity
    cbore_h: Quantity
    hole_d: Quantity
    pitch: Quantity
    end: Quantity
    end_min: Quantity
    end_max: Quantity
    screw: Bolt = M3
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Rail("{self.name}", length=...)'

    def holes(self, length: Quantity) -> list[Quantity]:
        """The holes' x along a rail of `length`: as many `pitch` apart as leave `end_min` at each end, centred."""
        L, p, e = length.value, self.pitch.value, self.end_min.value
        n = math.floor((L - 2 * e) / p + 1e-9) + 1
        first = (L - (n - 1) * p) / 2
        return [Quantity(round(first + k * p, 9), "length") for k in range(n)]


RAILS = {"MGN9": RailSpec("MGN9", *_s((9, 6.5, 6.0, 3.5, 3.5, 20, 30, 5, 15), HIWIN)),
         "MGN12": RailSpec("MGN12", *_s((12, 8, 6.0, 4.5, 3.5, 25, 35, 5, 20), HIWIN))}
MGN9, MGN12 = RAILS.values()


def rail(name: str = "MGN12") -> RailSpec:
    if name not in RAILS:
        _refuse("Rail", name, ", ".join(RAILS), "a RailSpec(...) of your own")
    return RAILS[name]


@dataclass(frozen=True, repr=False)
class CarriageSpec(_BoughtIn):
    """A miniature rail's block: `height` from the rail's base to its top, its underside `clearance` over the rail's
    base, `edge` from the rail's edge to its own, `width`; four `tap` holes `tap_depth` deep at `pitch_across` x
    `pitch_along`; `body` long, `length` with its end caps."""

    kind: ClassVar[str] = "carriage"
    aliases: ClassVar[tuple[str, ...]] = ("carriage", "rail block", "linear block", "mgn block")

    name: str
    rail: str
    height: Quantity
    clearance: Quantity
    edge: Quantity
    width: Quantity
    pitch_across: Quantity
    pitch_along: Quantity
    body: Quantity
    length: Quantity
    tap_depth: Quantity
    tap: Bolt = M3
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Carriage("{self.name}")'


_BLOCKS = {"MGN9C": ("MGN9", (10, 2.0, 5.5, 20, 15, 10, 18.9, 28.9, 3)),
           "MGN9H": ("MGN9", (10, 2.0, 5.5, 20, 15, 16, 29.9, 39.9, 3)),
           "MGN12C": ("MGN12", (13, 3.0, 7.5, 27, 20, 15, 21.7, 34.7, 3.5)),
           "MGN12H": ("MGN12", (13, 3.0, 7.5, 27, 20, 20, 32.4, 45.4, 3.5))}
CARRIAGES = {n: CarriageSpec(n, r, *_s(v, HIWIN)) for n, (r, v) in _BLOCKS.items()}
MGN9C, MGN9H, MGN12C, MGN12H = CARRIAGES.values()


def carriage(name: str = "MGN12C") -> CarriageSpec:
    if name not in CARRIAGES:
        _refuse("Carriage", name, ", ".join(CARRIAGES), "a CarriageSpec(...) of your own")
    return CARRIAGES[name]


# --- rotary -----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True, repr=False)
class BallBearingSpec(_BoughtIn, Bearing):
    """A deep-groove ball bearing (a catalog `Bearing`, so `hole.bore` and `fit()` take it): `bore` x `od` x
    `width`; the shoulders a spacer or a housing lip must keep to (NSK's abutment dimensions): `shaft_shoulder` the
    least diameter of a shaft-side shoulder or spacer, `housing_shoulder` the most of a housing lip, each for an open
    bearing and `_shielded`; `shaft_shoulder_max` where a maker gives one (NTN 608); a flanged one's `flange_d` x
    `flange_w`."""

    kind: str = field(default="bearing", init=False, repr=False)
    shaft_shoulder: Quantity | None = None
    housing_shoulder: Quantity | None = None
    shaft_shoulder_shielded: Quantity | None = None
    housing_shoulder_shielded: Quantity | None = None
    shaft_shoulder_max: Quantity | None = None
    flange_d: Quantity | None = None
    flange_w: Quantity | None = None
    source: str = field(default="", compare=False)

    aliases: ClassVar[tuple[str, ...]] = ("bearing", "ball bearing", "miniature bearing", "flanged bearing")

    @property
    def part(self) -> str:
        return f'BallBearing("{self.name}")'


_NSK = {  # d, D, B, da min open, da min shielded, Da max open, Da max shielded
    "623": (3, 10, 4, 4.2, 4.3, 8.8, 8.0), "624": (4, 13, 5, 5.6, 6.0, 11.4, 11.3),
    "625": (5, 16, 5, 7.0, 7.5, 14.0, 13.8), "626": (6, 19, 6, 8.0, 8.5, 17.0, 16.5),
    "688": (8, 16, 4, 9.6, 10.2, 14.4, 14.2), "608": (8, 22, 7, 10.0, 10.5, 20.0, 19.0),
}
_FLANGES = {"623": (11.5, 1), "624": (15, 1), "625": (18, 1), "626": (22, 1.5), "688": (18, 1), "608": (25, 1.5)}


def _ball(name: str, flanged: bool) -> BallBearingSpec:
    d, D, B, da, da_s, Da, Da_s = _s(_NSK[name], NSK)
    extra = dict(zip(("flange_d", "flange_w"), _s(_FLANGES[name], NSK))) if flanged else {}
    most = sourced(12.2 * mm, NTN) if name == "608" else None
    return BallBearingSpec(("F" if flanged else "") + name, d, D, B, shaft_shoulder=da, housing_shoulder=Da,
                           shaft_shoulder_shielded=da_s, housing_shoulder_shielded=Da_s, shaft_shoulder_max=most,
                           **extra)


BALL_BEARINGS = {b.name: b for b in [*(_ball(n, False) for n in _NSK), *(_ball(n, True) for n in _NSK)]}
B623, B624, B625, B626, B688, B608, F623, F624, F625, F626, F688, F608 = BALL_BEARINGS.values()


def ball_bearing(name: str = "608") -> BallBearingSpec:
    """A ball bearing by its number: 623, 624, 625, 626, 688, 608, or F (flanged) before it; a 2Z or 2RS suffix
    names the same bearing (use its `_shielded` shoulders)."""
    key = re.sub(r"(-?2?(ZZ|Z|RS|2RS))$", "", name.strip().upper()) if isinstance(name, str) else None
    if key not in BALL_BEARINGS:
        _refuse("BallBearing", name, ", ".join(_NSK) + " and their flanged F versions",
                'Bearing(name="6000", bore=10*mm, od=26*mm, width=8*mm)')
    return BALL_BEARINGS[key]


@dataclass(frozen=True, repr=False)
class PillowBlockSpec(_BoughtIn):
    """A housed bearing: `style` "flange" (KFL: its axis square to its `length` x `width` plate, `height` thick) or
    "pillow" (KP: its axis along `width`, `axis_h` over the base, `height` tall); two `hole_d` holes `hole_pitch`
    apart. Vendor-typical: each value's `tolerance` holds the vendors' spread."""

    kind: ClassVar[str] = "pillow_block"
    aliases: ClassVar[tuple[str, ...]] = ("pillow block", "flange bearing", "bearing housing", "kfl", "kp")

    name: str
    bore: Quantity
    length: Quantity
    width: Quantity
    height: Quantity
    hole_d: Quantity
    hole_pitch: Quantity
    axis_h: Quantity | None = None
    style: str = "flange"
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'PillowBlock("{self.name}")'


def _span(v: float, lo: float, hi: float, source: Source) -> Sourced:
    return sourced(v * mm, source, tolerance=(lo * mm, hi * mm))


KFL08 = PillowBlockSpec("KFL08", *_s((8,), KFL_VENDORS), _span(48, 47, 48, KFL_VENDORS), *_s((27, 11), KFL_VENDORS),
                        _span(5, 4.8, 5, KFL_VENDORS), _span(36.5, 36, 37, KFL_VENDORS))
KP08 = PillowBlockSpec("KP08", *_s((8, 55, 13, 29), KP_VENDORS), _span(5, 4.8, 5, KP_VENDORS),
                       *_s((42, 15), KP_VENDORS), style="pillow")
PILLOW_BLOCKS = {"KFL08": KFL08, "KP08": KP08}


def pillow_block(name: str = "KFL08") -> PillowBlockSpec:
    if name not in PILLOW_BLOCKS:
        _refuse("PillowBlock", name, ", ".join(PILLOW_BLOCKS), "a PillowBlockSpec(...) of your own")
    return PILLOW_BLOCKS[name]


# --- the tools that reach the screws ---------------------------------------------------------------------------------

@dataclass(frozen=True, repr=False)
class HexKey(_BoughtIn):
    """A DIN 911 hex key: `s` across flats, `e` across corners (max), `l1` the long arm, `l2` the short."""

    kind: ClassVar[str] = "hex_key"
    aliases: ClassVar[tuple[str, ...]] = ("hex key", "allen key", "allen wrench", "key")

    s: Quantity
    e: Quantity
    l1: Quantity
    l2: Quantity

    @property
    def name(self) -> str:
        return f"KEY{self.s.value:g}"

    @property
    def part(self) -> str:
        return f"reach(..., tool=hex_key({self.s.value:g}))"


KEYS = {s: HexKey(*_s((s, e, l1, l2), DIN_911)) for s, e, l1, l2 in (
    (1.5, 1.68, 45, 14), (2, 2.25, 50, 16), (2.5, 2.82, 56, 18), (3, 3.39, 63, 20), (4, 4.53, 70, 25),
    (5, 5.67, 80, 28), (6, 6.81, 90, 32), (8, 9.09, 100, 36))}
KEY_FOR = {2: 1.5, 2.5: 2, 3: 2.5, 4: 3, 5: 4, 6: 5, 8: 6}  # thread d -> key s (DIN 912; M2, M2.5 ISO 4762)


def hex_key(s: float) -> HexKey:
    """The DIN 911 key of size `s` (mm across flats, a number: `hex_key(2.5)`)."""
    if isinstance(s, Quantity):
        s = s.value
    if s not in KEYS:
        _refuse("hex key", s, f"DIN 911's {', '.join(f'{k:g}' for k in KEYS)}mm keys", "reach(..., room=...)")
    return KEYS[s]


def key_for(screw: Bolt) -> HexKey:
    """The key a socket screw of `screw`'s thread takes (DIN 912; ISO 10642's flat heads take this size too,
    conservatively: theirs is one smaller)."""
    d = round(screw.d.value, 6)
    if d not in KEY_FOR:
        _refuse("a hex key for", screw.name, "keys for M2 to M8", "reach(..., tool=hex_key(<its key>))")
    return KEYS[KEY_FOR[d]]


@dataclass(frozen=True, repr=False)
class Screwdriver(_BoughtIn):
    """A Phillips screwdriver: `shaft_d` x `blade` (its shaft's length), then a `handle_d` handle."""

    kind: ClassVar[str] = "screwdriver"
    aliases: ClassVar[tuple[str, ...]] = ("screwdriver", "driver", "phillips")

    tip: str
    shaft_d: Quantity
    blade: Quantity
    handle_d: Quantity

    @property
    def name(self) -> str:
        return self.tip

    @property
    def part(self) -> str:
        return f'reach(..., tool=screwdriver("{self.tip}"))'


PH1 = Screwdriver("PH1", *_s((4, 60, 18), WIHA_PH1))
PH2 = Screwdriver("PH2", *_s((6, 100, 36), WIHA_PH2))
SCREWDRIVERS = {"PH1": PH1, "PH2": PH2}


def screwdriver(tip: str) -> Screwdriver:
    if tip not in SCREWDRIVERS:
        _refuse("screwdriver", tip, "PH1 and PH2", "reach(..., room=...)")
    return SCREWDRIVERS[tip]


HAND_D, HAND_L = (sourced(20 * mm, HAND_TYPICAL),) * 2
FINGERS = sourced(20 * mm, HAND_TYPICAL)  # a thumb screw's finger zone: its knob + this across

NEMA14, NEMA17, NEMA23 = nema(14), nema(17), nema(23)

ITEMS = [NEMA14, NEMA17, NEMA23, *COUPLERS, TR8X2, TR8X8, T8, *RODS, *LINEAR_BEARINGS.values(),
         *SHAFT_SUPPORTS.values(), *BEARING_BLOCKS.values(), *RAILS.values(), *CARRIAGES.values(),
         *BALL_BEARINGS.values(), *PILLOW_BLOCKS.values(), *KEYS.values(), PH1, PH2]
```

`src/aicad/parts/__init__.py` (Task 2 adds the Part classes to it):

```python
"""Bought-in parts (D1 spec §1): `from aicad.parts import LM8UU, Nema, LinearBearing`. Each part's data is sourced
(`aicad.parts.data`; `aicad catalog lm8uu` prints it with its sources) and each is a `Part` (Task 2): `process =
"none"`, a material, a simple but dimensionally correct body, ports naming its mating faces and axes. Pure Python."""
from aicad.parts.data import *  # noqa: F403 (the data's names are the package's)
from aicad.parts.data import (ITEMS, PartError, ball_bearing, bearing_block, carriage, coupler, flange_nut, hex_key,
                              key_for, lead_screw, linear_bearing, nema, pillow_block, rail, rod, screwdriver,
                              shaft_support)

__all__ = [
    "B608", "B623", "B624", "B625", "B626", "B688", "COUPLER_5X5", "COUPLER_5X8", "COUPLER_6_35X8", "F608", "F623",
    "F624", "F625", "F626", "F688", "ITEMS", "KFL08", "KP08", "LM10LUU", "LM10UU", "LM12LUU", "LM12UU", "LM8LUU",
    "LM8UU", "MGN12", "MGN12C", "MGN12H", "MGN9", "MGN9C", "MGN9H", "NEMA14", "NEMA17", "NEMA23", "PH1", "PH2",
    "PartError", "ROD10", "ROD12", "ROD8", "SC10UU", "SC12UU", "SC8UU", "SK10", "SK12", "SK8", "T8", "TR8X2",
    "TR8X8", "ball_bearing", "bearing_block", "carriage", "coupler", "flange_nut", "hex_key", "key_for",
    "lead_screw", "linear_bearing", "nema", "pillow_block", "rail", "rod", "screwdriver", "shaft_support",
]
```

(`data.py` gets `__all__` of the same data names and spec classes, `NemaSpec` ... `Screwdriver`, so the star import is exact; the spec classes join `aicad.parts.__all__` too.)

- [ ] **Step 5: The catalog, the replies, materials, the code.**
  - `src/aicad/catalog/__init__.py`, before `lookup`:

```python
def all_items() -> list[object]:
    """The catalog's items, then the bought-in parts' (`aicad.parts.data.ITEMS`, D1), read when called: the catalog
    never imports `aicad.parts` while it loads."""
    from aicad.parts.data import ITEMS as BOUGHT_IN

    return [*ITEMS, *BOUGHT_IN]
```

    and in `lookup` (:601) `for item in all_items():`, the haystack's import name `(getattr(item, "import_name", None) if getattr(item, "bought_in", False) else import_name(item)) or ""`; `"all_items"` joins `__all__`.
  - `src/aicad/actions.py`, first in `catalog_item` (after the docstring's imports):

```python
    if getattr(item, "bought_in", False):  # D1: a bought-in part, its dimensions sourced, the call that places it
        out = {"kind": item.kind, "name": item.name, "module": "aicad.parts", "part": item.part}
        if item.import_name is not None:
            out["import"] = item.import_name
        out.update({k: _plain(v) for k, v in item.values().items()})
        out.update(item.extra())
        if isinstance(item, Bearing):
            out["fit"] = {mode: _plain(fit(item, mode, profile)) for mode in profile.fits}
        out["values"] = "typical" if item.typical else "datasheet"
        out["source"] = item.source_text
        return out
```

  - `src/aicad/replies.py`: in `catalog_text`, `bought = item.get("module") == "aicad.parts"`; `own` gains `("module", "part", "values", "source")` when `bought` (so an older item's line is unchanged); the head reads `f" (from {item.get('module', 'aicad')} import {item['import']})"`; after the dimensions, for `bought`: `cells.append(f"place it: {item['part']}")`, then `"typical values: check your part"` when `item["values"] == "typical"`, then `f"source {item['source']}"`. After the wood screws' lines:

```python
# D1: how to declare each kind of bought-in part the catalog lacks, shown under any item of that kind.
CUSTOM_BY_KIND = {
    "bearing": ['your own: Bearing(name="6000", bore=10*mm, od=26*mm, width=8*mm)  (a BallBearingSpec(...) of '
                'aicad.parts adds its shoulders)'],
    "motor": ['your own: Nema(spec=dataclasses.replace(parts.nema(17), length=38*mm, source="your motor\'s drawing"))'],
    "coupler": ['your own: Coupler(spec=CouplerSpec(name="MY_5X8", d1=5*mm, d2=8*mm, od=20*mm, length=26*mm, '
                'set_from_end=5*mm, source="the maker\'s drawing"))'],
    "lead_screw": ['your own: LeadScrew("Tr10x3", length=200*mm)  (any trapezoidal designation; "Tr8x8(P2)" for '
                   'four starts)'],
    "flange_nut": ['your own: FlangeNut(spec=FlangeNutSpec(name="MY_T8", thread_d=8*mm, flange_d=22*mm, '
                   'flange_t=3.5*mm, length=15*mm, body_d=10.2*mm, hole_d=3.5*mm, pcd=16*mm, source="..."))'],
    "rod": ['your own: Rod(spec=RodSpec(name="ROD6", d=6*mm, source="..."), length=150*mm)'],
    "linear_bearing": ['your own: LinearBearingSpec(name="LMK8UU", bore=8*mm, od=15*mm, length=24*mm, '
                       'groove_pitch=17.5*mm, groove_w=1.1*mm, groove_d=14.3*mm, source="the maker\'s drawing")'],
    "shaft_support": ['your own: ShaftSupport(spec=ShaftSupportSpec(name=..., shaft=..., axis_h=..., ...))'],
    "bearing_block": ['your own: BearingBlock(spec=BearingBlockSpec(name=..., shaft=..., axis_h=..., ...))'],
    "rail": ['your own: Rail(spec=RailSpec(name=..., width=..., height=..., ...), length=...)'],
    "carriage": ['your own: Carriage(spec=CarriageSpec(name=..., rail=..., height=..., ...))'],
    "pillow_block": ['your own: PillowBlock(spec=PillowBlockSpec(name=..., bore=..., length=..., ...))'],
    "hex_key": ["your own: reach(..., room=<the key's arm>)"],
    "screwdriver": ["your own: reach(..., room=<the blade's length>)"],
}
```

    and at the end of `catalog_text`, before `return lines + cards`: `for kind in dict.fromkeys(i["kind"] for i in out["items"]): lines += CUSTOM_BY_KIND.get(kind, [])` (a bolt's, an insert's, a contact's and a wood screw's lines are as before).
  - `src/aicad/process.py` `MATERIALS`: after `"stainless_316": 8.00,` add `"brass": 8.50,  # typical: free-cutting brass (CW614N, C36000), 8.4 to 8.5` and `"fr4": 1.85,  # typical: FR-4 circuit board, 1.8 to 1.9`.
  - `src/aicad/diagnostics.py` `STOPPING`: after `"bad-gear",` add the comment `# a bought-in part (aicad.parts, D1) of a size or variant its tables lack, naming those they have` and `"bad-part",`. Main spec §4.2, after `bad-thread`'s bullet: "- `bad-part` (error): a bought-in part (`aicad.parts`) of a size or variant the tables lack, naming the sizes they have: `Nema size 11: aicad.parts has NEMA 14, 17 and 23 (Nema(17)); a part of your own is ...` (*D1*)".
  - `src/aicad/skills/__init__.py` `_check_match_values`: `from aicad.catalog import all_items`; `kinds` and `names` from `all_items()` (the bought-in kinds become valid `hardware` values: Task 9's skill names them).
  - `tests/test_meta.py:72-74`: `PURE` gains `"aicad.parts"` (reason: the new pure layer, spec "pure modules (catalog, aicad.parts' data, the mech kit)").

- [ ] **Step 6: Run the tests:** `uv run pytest tests/parts/test_data.py tests/parts/test_catalog.py tests/test_catalog.py tests/test_cli.py tests/test_meta.py tests/cards/test_nema_motor.py tests/test_skills_lib.py -q`. Expected: all pass (the catalog's older lines are unchanged: `tests/test_catalog.py` and `tests/test_cli.py:466` pin them).

- [ ] **Step 7: Commit:**

```bash
git add src/aicad/parts tests/parts src/aicad/cards/nema_motor.py src/aicad/catalog/__init__.py src/aicad/actions.py \
  src/aicad/replies.py src/aicad/process.py src/aicad/diagnostics.py src/aicad/skills/__init__.py tests/test_meta.py \
  docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "D1 Task 1: aicad.parts' sourced data (motors, couplers, lead screws, rods, LM bearings, SK/SC, MGN, ball bearings, pillow blocks, DIN 911 keys), the catalog finds them, brass and fr4, bad-part

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: The bought-in parts as `Part`s: bodies and ports

**Files:**
- Create: `src/aicad/parts/motors.py`, `src/aicad/parts/screws.py`, `src/aicad/parts/linear.py`, `src/aicad/parts/rotary.py`, `tests/parts/test_bodies.py`.
- Modify: `src/aicad/parts/__init__.py` (the Part classes join the names and `__all__`).

**Interfaces:**
- *Consumes:* Task 1's spec classes and lookups; `aicad.core` (`Part`, `Box`, `Cylinder`, `Extrude`, `Holes`, `Sketch`, `Datum`, `Length`); `aicad.hole` (`tapped`, `clearance`); `aicad.catalog.M3`, `M5`.
- *Produces:* the Part classes (each `process = "none"`, a material, a `spec` param of its spec class, `.spec`):
  - `Nema(size=17, length=None, *, spec=None)` (steel): origin the flange face's centre, +z out of the face; body −z; ports `face` (z = 0, n +z), `shaft` (z = pilot_h, n +z), `shaft_tip` (z = pilot_h + shaft_length, n +z), `screws` (the tapped holes, a hole pattern, `hardware` the screw); the face port's `hardware` is the spec (skill matching, Task 9).
  - `Coupler(d1=5*mm, d2=8*mm, kind="helical", *, spec=None)` (aluminium_6061): z 0 to length; `end_a` (z = 0, n −z), `end_b` (z = length, n +z), `seat_a` (z = length/2 − 0.5, n −z: where the d1 shaft's tip sits; `joint(motor.shaft_tip, coupler.seat_a)`), `seat_b` (z = length/2 + 0.5, n +z; `joint(coupler.seat_b, screw.top)`), `set_a`, `set_b` (frames on the outside at `set_from_end` from each end, n +x, `hardware` the set screw: `reach` takes them).
  - `LeadScrew(designation="Tr8x2", length=150*mm, *, spec=None)` (stainless_316): a Ø d rod z 0 to length; `bottom`, `top` face ports; `.lead`, `.thread`.
  - `FlangeNut(name="T8", *, spec=None)` (brass): the flange's body-side face at z = 0; flange −flange_t to 0, body 0 to length − flange_t, the thread's bore through; `flange` (z = 0, n +z), `screws` (the 4 holes, `hole.clearance(M3, "loose")`, `hardware` M3).
  - `Rod(d=8*mm, length=100*mm, *, spec=None)` (steel): z 0 to length; `bottom`, `top`.
  - `LinearBearing(name="LM8UU", *, spec=None)` (steel): z 0 to length, its bore through; `bottom`, `top`, `groove_a`, `groove_b` (frames at the grooves' centres, n +z).
  - `ShaftSupport(name="SK8", *, spec=None)` (aluminium_6061): base on z = 0, the rod's axis along +y at z = axis_h; `base` (n −z), `axis` (a frame on the axis, n +y), `screws` (2 holes, `hole.clearance(M5)`: S 5.5).
  - `BearingBlock(name="SC8UU", *, spec=None)` (aluminium_6061): base on z = 0, axis along +y at z = axis_h; `base`, `top`, `axis`, `screws` (4 taps).
  - `Rail(name="MGN12", length=200*mm, *, spec=None)` (steel): along +x from 0, base on z = 0; `base`, `top`, `screws` (counterbored).
  - `Carriage(name="MGN12C", *, spec=None)` (steel): the rail's frame (base z = 0, the block centred on x = 0, y = 0); `top`, `screws` (4 taps).
  - `BallBearing(name="608", *, spec=None)` (steel): z 0 to width (a flanged one's flange at the bottom); `bottom`, `top`.
  - `PillowBlock(name="KFL08", *, spec=None)` (steel): base on z = 0; `base`, `axis`, `screws`.

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_bodies.py`:

```python
"""aicad.parts' bodies and ports (D1 Task 2, spec §1): each builds, is `process = "none"` with a material, has the
drawing's extent, and mates by its ports (a motor on a plate, its coupler on the shaft, the lead screw in the
coupler: clear of each other, the shaft in its seat)."""
import pytest

from aicad import Assembly, Box, Datum, Part, build, joint, mm, no_interference
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, is_valid, solids_of
from aicad.parts import (BallBearing, BearingBlock, Carriage, Coupler, FlangeNut, LeadScrew, LinearBearing, Nema,
                         PillowBlock, Rail, Rod, ShaftSupport)
from aicad.parts import data


def _box(part) -> tuple:
    return tuple(round(c, 3) for c in bounds(evaluate(part).body.shape))


@pytest.mark.parametrize("part", [Nema(17), Nema(14), Nema(23), Coupler(5 * mm, 8 * mm), LeadScrew("Tr8x2", 150 * mm),
                                  FlangeNut("T8"), Rod(8 * mm, 100 * mm), LinearBearing("LM8UU"), ShaftSupport("SK8"),
                                  BearingBlock("SC8UU"), Rail("MGN12", 200 * mm), Carriage("MGN12C"),
                                  BallBearing("608"), BallBearing("F608"), PillowBlock("KFL08"), PillowBlock("KP08")],
                         ids=lambda p: type(p).__name__)
def test_each_builds_one_valid_solid_bought_in(part):
    body = evaluate(part).body.shape
    assert is_valid(body) and len(solids_of(body)) == 1
    assert part.process == "none" and part.material in ("steel", "aluminium_6061", "brass", "stainless_316")
    result = build(part)
    assert result.ok, [d.message for d in result.diagnostics]


def test_the_nema_17_has_the_drawings_extent():
    x0, y0, z0, x1, y1, z1 = _box(Nema(17))
    assert (x0, x1, z0, z1) == (-21.15, 21.15, -40.0, 26.0)  # 42.3 square, 40 long behind the face; 2 + 24 in front
    assert (y0, y1) == (-28.15, 21.15)  # the connector's 7mm keep-out on -y


def test_the_flat_is_the_last_15mm_and_4_5_across():
    m = evaluate(Nema(17))
    from aicad.kernel.faces import faces_of, is_planar
    from OCP.BRepAdaptor import BRepAdaptor_Surface

    flats = [f for f in faces_of(m.body.shape) if is_planar(f)
             and abs(BRepAdaptor_Surface(f).Plane().Axis().Direction().Y()) > 0.99]
    ys = sorted({round(BRepAdaptor_Surface(f).Plane().Location().Y(), 6) for f in flats})
    assert 2.0 in ys  # the flat 4.5 across a 5mm shaft: 2.0 from its axis on +y
    from aicad.kernel.faces import extent_along
    flat = next(f for f in flats if abs(BRepAdaptor_Surface(f).Plane().Location().Y() - 2.0) < 1e-6)
    lo, hi = extent_along(flat, (0, 0, 0), (0, 0, 1))
    assert (round(lo, 6), round(hi, 6)) == (11.0, 26.0)


class Drive(Assembly):
    """The probe's drive: a plate, a NEMA 17 on it shaft down, its coupler, the lead screw up into the coupler."""

    def build(self):
        self.plate = _Plate()
        self.motor = Nema(17)
        joint(self.plate.seat, self.motor.face)
        self.coupler = Coupler(5 * mm, 8 * mm)
        joint(self.motor.shaft_tip, self.coupler.seat_a)
        self.screw = LeadScrew("Tr8x2", 150 * mm)
        joint(self.coupler.seat_b, self.screw.top)

    def checks(self):
        yield no_interference(self.motor, self.coupler)
        yield no_interference(self.coupler, self.screw)
        yield no_interference(self.motor, self.plate)


class _Plate(Part):
    """A 60mm plate at z = 0..8 with a 23mm hole for the pilot and the shaft; the motor sits on its top."""

    def build(self):
        from aicad import Holes

        self.slab = Box(60 * mm, 60 * mm, 8 * mm)
        self.pilot = Holes(23 * mm).through(self.slab.top)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 8 * mm), normal="+z")
        self.port("seat", self.seat)


@pytest.fixture(scope="module")
def drive():
    return build(Drive())


def test_the_drive_mates_by_its_ports(drive):
    assert drive.ok, [d.message for d in drive.diagnostics]
    assert all(c.status == "pass" for c in drive.checks), [c.message for c in drive.checks]


def test_the_motor_shaft_hangs_into_the_coupler():
    built = evaluate(Drive())
    motor, coupler, screw = (built.children[n] for n in ("motor", "coupler", "screw"))
    m, c, s = (bounds(b.shape) for b in (motor, coupler, screw))
    assert round(m[5], 6) == 48.0  # 40mm body above the plate's top (8)
    assert round(m[2], 6) == 8 - 26.0  # shaft tip 26mm below the face
    assert round(c[5] - (8 - 26.0), 6) == 25 / 2 - 0.5  # the coupler's end 12mm above the tip: the tip in seat_a
    assert round(s[5], 6) == round(c[2] + 25 / 2 - 0.5, 6)  # the screw's top at seat_b


def test_ports_name_their_hardware():
    nut = FlangeNut("T8").record()
    assert nut.ports["screws"].hardware.name == "M3" and "flange" in nut.ports
    motor = Nema(17).record()
    assert set(motor.ports) >= {"face", "shaft", "shaft_tip", "screws"}
    assert motor.ports["face"].hardware is data.NEMA17
    assert Coupler().record().ports["set_a"].hardware.name == "M3"


def test_a_bad_size_is_bad_part_at_the_constructing_line():
    from aicad.parts import PartError

    with pytest.raises(PartError) as exc:
        LinearBearing("LM9UU")
    assert exc.value.code == "bad-part" and "tests/parts/test_bodies.py:" in exc.value.source


def test_the_rail_holes_are_centred_at_its_pitch():
    holes = data.MGN12.holes(200 * mm)
    assert [h.value for h in holes] == [12.5, 37.5, 62.5, 87.5, 112.5, 137.5, 162.5, 187.5]
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/parts/test_bodies.py -q` gives `ImportError: cannot import name 'BallBearing' from 'aicad.parts'`.

- [ ] **Step 3: The motors.** `src/aicad/parts/motors.py`:

```python
"""Motors and couplers (D1 spec §1): `Nema` and `Coupler`, bought-in parts with sourced dimensions
(`aicad.parts.data`). Pure Python."""
from aicad.catalog import M3, M5
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Holes
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, mm
from aicad.hole import clearance, tapped
from aicad.parts.data import CouplerSpec, NemaSpec, coupler, nema


def _plain(q: Quantity) -> Quantity:
    return Quantity(q.value, q.dim)


class Nema(Part):
    """A NEMA 14, 17 or 23 stepper (`Nema(17, length=40*mm)`; the body lengths are the drawings' families). Origin
    the flange face's centre, +z out of it: the body behind (−z), the pilot boss and the shaft in front, the D-flat
    the shaft's last `flat_length` facing +y, the connector's keep-out at the rear on −y. Ports: `face` (the flange
    face, n +z: `joint(self.plate.seat, self.motor.face)`), `shaft` (the boss face on the axis, n along the shaft),
    `shaft_tip`, `screws` (the tapped holes: `screw_fits(M3, 8*mm, through=plate.holes, into=motor.screws)`)."""

    process = "none"
    material = "steel"
    spec: NemaSpec = nema(17)

    def __init__(self, size=None, length=None, **params):
        if size is not None or length is not None:
            params["spec"] = nema(17 if size is None else size, length)
        super().__init__(**params)

    def build(self):
        s = self.spec
        f, L = _plain(s.flange), _plain(s.length)
        self.body = Box(f, f, L).at(0 * mm, 0 * mm, -L)
        self.pilot = Cylinder(_plain(s.pilot) / 2, _plain(s.pilot_h))
        round_part = _plain(s.shaft_length) - _plain(s.flat_length)
        self.shaft_round = Extrude(Sketch.circle(_plain(s.shaft) / 2).on(self.pilot.top), round_part)
        self.shaft_flat = Extrude(Sketch.d_shape(_plain(s.shaft), _plain(s.flat)).on(self.shaft_round.end),
                                  _plain(s.flat_length))
        w, h, proud = (_plain(c) for c in s.connector)
        self.connector = Box(w, proud, h).at(0 * mm, -(f / 2 + proud / 2), -L)
        if s.tapped is not None:
            self.screw_holes = Holes(tapped(s.screw), _plain(s.tapped), at=s.pattern()).through(self.body.top)
        else:  # NEMA 23: the flange's through holes, 5mm deep (a typical flange)
            self.screw_holes = Holes(clearance(M5, "close"), 5 * mm, at=s.pattern()).through(self.body.top)
        self.face_frame = Datum.frame(normal="+z")
        self.shaft_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.pilot_h)), normal="+z")
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.pilot_h) + _plain(s.shaft_length)), normal="+z")
        self.port("face", self.face_frame, hardware=s)
        self.port("shaft", self.shaft_frame)
        self.port("shaft_tip", self.tip_frame)
        self.port("screws", self.screw_holes, hardware=s.screw)


class Coupler(Part):
    """A helical shaft coupler (`Coupler(5*mm, 8*mm)`, vendor-typical Ø19 x 25mm): z 0 to its length, the d1 bore
    from the bottom, d2 from the top. Ports `end_a`/`end_b` (its end faces), `seat_a`/`seat_b` (where each shaft's
    tip sits, 0.5mm either side of the middle: `joint(self.motor.shaft_tip, self.coupler.seat_a)`), `set_a`/`set_b`
    (the set screws' heads on its side, n +x, M3: `reach(self.coupler.set_a)`)."""

    process = "none"
    material = "aluminium_6061"
    spec: CouplerSpec = coupler()

    def __init__(self, d1=None, d2=None, kind="helical", **params):
        if d1 is not None or d2 is not None or kind != "helical":
            params["spec"] = coupler(5 * mm if d1 is None else d1, 8 * mm if d2 is None else d2, kind)
        super().__init__(**params)

    def build(self):
        s = self.spec
        L, r = _plain(s.length), _plain(s.od) / 2
        self.body = Cylinder(r, L)
        self.bore_a = Holes(_plain(s.d1), L / 2 + 1 * mm).through(self.body.bottom)
        self.bore_b = Holes(_plain(s.d2), L / 2).through(self.body.top)
        e = _plain(s.set_from_end)
        self.end_a_frame = Datum.frame(normal="-z")
        self.end_b_frame = Datum.frame(at=(0 * mm, 0 * mm, L), normal="+z")
        self.seat_a_frame = Datum.frame(at=(0 * mm, 0 * mm, L / 2 - 0.5 * mm), normal="-z")
        self.seat_b_frame = Datum.frame(at=(0 * mm, 0 * mm, L / 2 + 0.5 * mm), normal="+z")
        self.set_a_frame = Datum.frame(at=(r, 0 * mm, e), normal="+x")
        self.set_b_frame = Datum.frame(at=(r, 0 * mm, L - e), normal="+x")
        self.port("end_a", self.end_a_frame, hardware=s)
        self.port("end_b", self.end_b_frame)
        self.port("seat_a", self.seat_a_frame)
        self.port("seat_b", self.seat_b_frame)
        self.port("set_a", self.set_a_frame, hardware=s.set_screw)
        self.port("set_b", self.set_b_frame, hardware=s.set_screw)
```

  `Box(dx, dy, dz)` is centred in x and y with z from 0, `.at(x, y, z)` moves that base point (as the probe's `Motor` uses it); `Cylinder(r, h)` stands at the origin along +z. If `Datum.frame(normal="-z")` or a datum port's `hardware=` is refused by `port()` (`bad-port`), stop and report: Task 6's `reach` reads a port's `hardware`.

- [ ] **Step 4: The screws, the linear and the rotary parts.** `src/aicad/parts/screws.py`:

```python
"""Lead screws and their nuts (D1 spec §1): `LeadScrew` (a plain rod, its thread cosmetic: designation, lead and
length) and `FlangeNut` (vendor-typical T8). Pure Python."""
from aicad.catalog import M3
from aicad.core.datums import Datum
from aicad.core.features import Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import Length, Quantity, mm
from aicad.hole import clearance
from aicad.parts.data import FlangeNutSpec, LeadScrewSpec, flange_nut, lead_screw


def _plain(q: Quantity) -> Quantity:
    return Quantity(q.value, q.dim)


class LeadScrew(Part):
    """A trapezoidal lead screw (`LeadScrew("Tr8x2", 150*mm)`), modelled as its major diameter, z 0 to `length`;
    `.lead` and `.thread` (`thread.trapezoidal`'s form) are its thread's. Ports `bottom`, `top`."""

    process = "none"
    material = "stainless_316"
    spec: LeadScrewSpec = lead_screw("Tr8x2")
    length: Length = 150 * mm

    def __init__(self, designation=None, length=None, **params):
        if designation is not None:
            params["spec"] = lead_screw(designation)
        if length is not None:
            params["length"] = length
        super().__init__(**params)

    @property
    def lead(self) -> Quantity:
        return self.spec.lead

    @property
    def thread(self):
        return self.spec.thread

    def build(self):
        self.rod = Cylinder(_plain(self.spec.d) / 2, self.length)
        self.port("bottom", self.rod.bottom, hardware=self.spec)
        self.port("top", self.rod.top)


class FlangeNut(Part):
    """A lead screw's flange nut (`FlangeNut("T8")`, vendor-typical): the flange's body-side face at z = 0, the
    flange below it, the body rising from it, the thread's bore through. Ports `flange` (that face, n +z: put it
    under the carriage, `joint(self.carriage.nut_seat, self.nut.flange)`, so the carriage's weight bears on it) and
    `screws` (its four holes, drawn as ISO 273's loose M3 for the vendors' 3.5mm)."""

    process = "none"
    material = "brass"
    spec: FlangeNutSpec = flange_nut("T8")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = flange_nut(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        t = _plain(s.flange_t)
        self.flange_disc = Cylinder(_plain(s.flange_d) / 2, t).at(0 * mm, 0 * mm, -t)
        self.body = Cylinder(_plain(s.body_d) / 2, _plain(s.length) - t).on(self.flange_disc.top)
        self.bore = Holes(_plain(s.thread_d)).through(self.body.top)
        self.holes = Holes(clearance(M3, "loose"), at=s.pattern()).through(self.flange_disc.bottom)
        self.flange_frame = Datum.frame(normal="+z")
        self.port("flange", self.flange_frame, hardware=s)
        self.port("screws", self.holes, hardware=M3)
```

`src/aicad/parts/linear.py` and `src/aicad/parts/rotary.py` follow the same pattern (a `spec` param, a constructor taking the name, `process = "none"`, `_plain` before geometry; every port named in Interfaces):

```python
"""Rods, linear bearings, their supports and housings, miniature rails and their carriages (D1 spec §1). Pure."""
from aicad.catalog import M5
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import Length, Quantity, mm
from aicad.core.xyz import xyz
from aicad.hole import clearance, tapped
from aicad.parts.data import (BearingBlockSpec, CarriageSpec, LinearBearingSpec, RailSpec, RodSpec, ShaftSupportSpec,
                              bearing_block, carriage, linear_bearing, rail, rod, shaft_support)


def _plain(q: Quantity) -> Quantity:
    return Quantity(q.value, q.dim)


class Rod(Part):
    """A hardened guide rod (`Rod(8*mm, length=173*mm)`), z 0 to `length`. Ports `bottom`, `top`."""

    process = "none"
    material = "steel"
    spec: RodSpec = rod(8 * mm)
    length: Length = 100 * mm

    def __init__(self, d=None, length=None, **params):
        if d is not None:
            params["spec"] = rod(d)
        if length is not None:
            params["length"] = length
        super().__init__(**params)

    def build(self):
        self.body = Cylinder(_plain(self.spec.d) / 2, self.length)
        self.port("bottom", self.body.bottom, hardware=self.spec)
        self.port("top", self.body.top)


class LinearBearing(Part):
    """A linear bushing (`LinearBearing("LM8UU")`), z 0 to its length, its rod's bore through (the rod touches it).
    Ports `bottom`, `top`, `groove_a`, `groove_b` (frames at its grooves' centres, n +z: a clip's place)."""

    process = "none"
    material = "steel"
    spec: LinearBearingSpec = linear_bearing("LM8UU")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = linear_bearing(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.body = Cylinder(_plain(s.od) / 2, _plain(s.length))
        self.bore = Holes(_plain(s.bore)).through(self.body.top)
        a, b = s.grooves()
        self.groove_a_frame = Datum.frame(at=(0 * mm, 0 * mm, a), normal="+z")
        self.groove_b_frame = Datum.frame(at=(0 * mm, 0 * mm, b), normal="+z")
        self.port("bottom", self.body.bottom, hardware=s)
        self.port("top", self.body.top)
        self.port("groove_a", self.groove_a_frame)
        self.port("groove_b", self.groove_b_frame)


class ShaftSupport(Part):
    """A rod's end support (`ShaftSupport("SK8")`): its base on z = 0 (W along x, B along y), an upright block, the
    rod's bore along +y at z = axis_h. Ports `base` (n −z), `axis` (n +y), `screws` (two Ø5.5 holes: M5)."""

    process = "none"
    material = "aluminium_6061"
    spec: ShaftSupportSpec = shaft_support("SK8")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = shaft_support(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.base_plate = Box(_plain(s.width), _plain(s.thickness), _plain(s.base_t))
        self.block = Box(_plain(s.block_w), _plain(s.thickness), _plain(s.height))
        self.axis_frame = Datum.frame(at=(0 * mm, -_plain(s.thickness) / 2, _plain(s.axis_h)), normal="+y")
        self.rod_bore = Holes(_plain(s.shaft)).through(self.block.front)
        half = _plain(s.hole_pitch) / 2
        self.holes = Holes(clearance(M5), at=[xyz(x=-half, y=0 * mm), xyz(x=half, y=0 * mm)]).through(
            self.base_plate.bottom)
        self.port("base", self.base_plate.bottom, hardware=s)
        self.port("axis", self.axis_frame)
        self.port("screws", self.holes, hardware=M5)
```

(`BearingBlock`: `Box(width, length, height)` on z = 0, a Ø shaft bore along +y through `body.front` at `xyz(x=0, z=axis_h)`, four `Holes(tapped(spec.tap), spec.tap_depth, at=[(±pitch_across/2, ±pitch_along/2)])` through `body.top`, ports `base`, `top`, `axis`, `screws` (hardware the tap). `Rail(name, length)`: `Box(length, width, height).at(length/2, 0, 0)` (x 0 to length), `Holes(clearance(spec.screw, "loose", seat="counterbore", recess=spec.cbore_h − 3*mm), at=[xyz(x=x, y=0) for x in spec.holes(length)]).through(body.top)` (MGN12's 4.5mm counterbore is M3's 3mm head + 1.5; MGN9's 3.5mm + 0.5), ports `base`, `top`, `screws`. `Carriage(name)`: `Box(length, width, height − clearance).at(0, 0, clearance)` less a rail channel `Box(length, rail width, rail height − clearance)` cut from its underside (`Extrude(Sketch.rect(...).on(body.bottom), ..., cut=True)`; the rail touches it), `Holes(tapped(spec.tap), spec.tap_depth, at=[(±pitch_along/2, ±pitch_across/2)]).through(body.top)`, ports `top`, `screws`. `rotary.py`: `BallBearing(name)` a `Cylinder(od/2, width)` with its bore through, a flanged one's `Cylinder(flange_d/2, flange_w)` at the bottom fused under it; ports `bottom` (hardware the spec), `top`. `PillowBlock(name)`: "flange": `Box(length, width, height)` with the bore along +z through and two `Holes(hole_d)` at ±hole_pitch/2 on x; "pillow": `Box(length, width, height)` (width along y), the bore along +y at z = axis_h, two holes through the base; ports `base`, `axis`, `screws` (M5 hardware). Each class docstring states its frame as the Interfaces list does.)

  `src/aicad/parts/__init__.py` gains `from aicad.parts.linear import BearingBlock, Carriage, LinearBearing, Rail, Rod, ShaftSupport`, `from aicad.parts.motors import Coupler, Nema`, `from aicad.parts.rotary import BallBearing, PillowBlock`, `from aicad.parts.screws import FlangeNut, LeadScrew`, and the twelve names in `__all__`.

- [ ] **Step 5: Run the tests:** `uv run pytest tests/parts/ -q`. Expected: all pass. If a body's extent differs from the test by a shape's construction (a `Box` placement), fix the body, not the test: the numbers are the drawings'.

- [ ] **Step 6: Commit:**

```bash
git add src/aicad/parts tests/parts/test_bodies.py
git commit -m "D1 Task 2: aicad.parts' bought-in Parts (Nema, Coupler, LeadScrew, FlangeNut, Rod, LinearBearing, ShaftSupport, BearingBlock, Rail, Carriage, BallBearing, PillowBlock): process none, a material, bodies and ports

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: The NEMA card: shaft fields from the shared data, and a teardropped pilot

**Files:**
- Modify: `src/aicad/cards/nema_motor.py` (`NemaFace` :184-228: the fields `shaft_length`, `flat_length`, `flat`; `face()` :254-267 passes them; `_pilot` :111-117 and `pilot_fit` :122-137: the round part; `bolt_square` :158-161 centres on it; the `pilot-fit` rule text), `src/aicad/cards/_core.py` (`Measure` protocol :224-310: `round_wall`), `src/aicad/kernel/cards.py` (`KernelMeasure.round_wall`, after `diameter` :403-418).
- Test: `tests/cards/test_nema_motor.py` (new tests appended; no existing test changes).

**Interfaces:**
- *Consumes:* Task 1's `SHAFT_L_17` ... `FLAT_23`; `KernelMeasure._pattern`, `_holes`, `_faces_target`, `_axis`, `_radii`, `_surface_type`, `GeomAbs_Cylinder` (kernel/cards.py).
- *Produces:*
  - `NemaFace.shaft_length`, `.flat_length`, `.flat` (`Sourced`, the very objects `aicad.parts.data.nema()` reads); `aicad card nema_motor` lists them.
  - `Measure.round_wall(role) -> tuple[Quantity, tuple[Quantity, Quantity, Quantity]]`: the diameter of a role's round wall (its cylinders, all on one axis line, else `not-measurable`) and a point on that axis.
  - `pilot-fit`: a pilot whose two spans differ passes when its round part fits and the hole holds the boss's circle every way; `bolt-square` centres on the round part.

- [ ] **Step 1: Write the failing tests,** appended to `tests/cards/test_nema_motor.py`:

```python
# --- D1 Task 3: the shaft, and a teardropped pilot ------------------------------------------------------------------


def test_the_shaft_fields_are_the_shared_data():
    from aicad.parts import data

    assert (N17.shaft_length, N17.flat_length, N17.flat) == (24 * mm, 15 * mm, 4.5 * mm)
    assert (N23.shaft_length, N23.flat_length, N23.flat) == (20.6 * mm, 15 * mm, 5.8 * mm)
    assert data.nema(17).shaft_length is N17.shaft_length and data.nema(23).flat is N23.flat
    assert N17.shaft_length.source.kind == "maker" and "MOONS" in str(N17.shaft_length.source)


def test_aicad_card_nema_motor_lists_the_shaft(capsys):
    assert main(["card", "nema_motor"]) == 0
    out = capsys.readouterr().out
    assert "    flat_length = 15mm  (MOONS' hybrid stepper motors catalog, p. 37, MS17HD dimensional drawing)" in \
        out.splitlines()


class Upright(Part):
    """A 70mm plate standing upright (its face square to y), printed flat side down on FDM: the pilot's axis is
    horizontal, so a spec-made bore is a teardrop; `pilot` is that bore's nominal diameter."""

    process = "fdm"
    pilot_d = 21.95 * mm  # hole.bore(21.95, "slide") prints 22.35mm: inside 22.3 to 22.5mm
    shift = (0 * mm, 0 * mm)

    def build(self):
        from aicad import hole

        self.plate = Box(70 * mm, 5 * mm, 70 * mm)
        self.pilot = Holes(hole.bore(self.pilot_d, fit="slide"), at=[(0 * mm, 35 * mm)]).through(self.plate.front)
        places = [(u + self.shift[0], v + 35 * mm + self.shift[1]) for u, v in N17.pattern()]
        self.holes = Holes(clearance(M3), at=places).through(self.plate.front)
        self.follows(N17, pilot=self.pilot, holes=self.holes)


def test_a_teardropped_pilot_on_fdm_passes_both_rules():
    """Spec §5: the card measures the pilot's round part and checks the teardrop's point lies outside the boss."""
    from aicad.profile import Profile

    result = build(Upright(), Profile(process="fdm"))
    rules = {c.name.split(": ")[-1]: c for c in result.checks if c.name.startswith("follows")}
    assert all(c.status == "pass" for c in rules.values()), [c.message for c in rules.values()]
    pilot = next(c for c in rules.values() if "pilot-fit" in c.name)
    assert "teardrop" in str(pilot.measured)


def test_a_teardrop_whose_round_part_is_small_fails_pilot_fit():
    from aicad.profile import Profile

    small = type("Small", (Upright,), {"pilot_d": 21.5 * mm})
    check = assert_fails_alone(build(small(), Profile(process="fdm")), "pilot-fit")
    assert "21.9mm" in str(check.measured)


def test_bolt_square_centres_on_the_teardrops_round_part():
    from aicad.profile import Profile

    off = type("Off", (Upright,), {"shift": (0 * mm, 0.5 * mm)})
    assert_fails_alone(build(off(), Profile(process="fdm")), "bolt-square")


def test_a_d_shaped_pilot_still_fails_as_not_round():
    class DPilot(Plate):
        def build(self):
            self.plate = Box(70 * mm, 70 * mm, 5 * mm)
            self.pilot = Extrude(Sketch.d_shape(22.4 * mm, 20 * mm).on(self.plate.top), 5 * mm, cut=True)
            self.holes = Holes(clearance(M3), at=N17.pattern()).through(self.plate.top)
            self.follows(N17, pilot=self.pilot, holes=self.holes)

    check = assert_fails_alone(build(DPilot()), "pilot-fit")
    assert str(check.measured).endswith("not round")
```

`test_a_slotted_pilot_fails_pilot_fit_as_not_round` (:128-137) stays as it is and must still pass: a slot's two arcs lie on two axes.

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/cards/test_nema_motor.py -q -k "shaft or teardrop or round_part or d_shaped"` gives `AttributeError: 'Nema17' object has no attribute 'shaft_length'`.

- [ ] **Step 3: The fields.** In `NemaFace` (after `shaft: Sourced`): `shaft_length: Sourced`, `flat_length: Sourced`, `flat: Sourced`; the docstring: "the `shaft` (`shaft_length` from the boss face, a D-flat `flat` across over its last `flat_length`; MOONS)". In `face()`: `Nema17(..., shaft=SHAFT_17, shaft_length=SHAFT_L_17, flat_length=FLAT_L_17, flat=FLAT_17, ...)` and `Nema23(..., shaft=SHAFT_23, shaft_length=SHAFT_L_23, flat_length=FLAT_L_23, flat=FLAT_23, ...)`. Being `Sourced` fields of the spec, `aicad card` lists them and `tests/test_cards_sources.py` checks their sources.

- [ ] **Step 4: `round_wall`.** In `aicad/cards/_core.py`'s `Measure` (after `diameter`):

```python
    def round_wall(self, role: str) -> tuple[Quantity, tuple[Quantity, Quantity, Quantity]]:
        """The diameter of a role's round wall (its cylinders, a hole pattern's holes' walls) and a point on its
        axis (D1): a teardrop's arc, a round hole's wall. Cylinders of different radii, or on different axis lines
        (a slot's two arcs), are `not-measurable`."""
```

  In `src/aicad/kernel/cards.py`, after `diameter`:

```python
    def round_wall(self, role: str) -> tuple[Quantity, tuple[Quantity, Quantity, Quantity]]:
        path = self.path(role)
        with _measuring(path):
            if self._pattern(role) is not None:
                faces = [f for _, hole in self._holes(role) for f in hole.faces]
            else:
                faces = list(self._faces_target(role).faces)
            round_faces = [f for f in faces if _surface_type(f) == GeomAbs_Cylinder]
            if not round_faces:
                raise not_measurable(f"{path} has no round wall, so it has no round part")
            point, d = _axis(round_faces[:1], path)
            radii = _radii(round_faces)
            for f in round_faces[1:]:
                if not _coaxial_line(f, (point, d)):
                    raise not_measurable(f"{path}'s round faces lie on different axes (a slot's ends): not one round "
                                         "part")
            if max(radii) - min(radii) > 1e-6:
                raise not_measurable(f"{path}'s round faces have different radii")
        return Quantity(round(2 * radii[0], 9) + 0.0, "length"), _point(point)
```

  with `_coaxial_line(face, axis)`: the face's cylinder axis parallel to `axis[1]` within 1e-9 (as a cosine) and its location within 1e-6mm of the line (`_off_line` as `hole_checks._off_axis` computes it). `_point` (kernel/cards.py:90) makes the Quantities.

- [ ] **Step 5: The rule.** In `nema_motor.py`:

```python
def _pilot(m) -> tuple[float, float, tuple, tuple, tuple, float | None]:
    """`(d1, d2, axis, (p1, p2), (c1, c2), round_d)`: the pilot's wall measured across it two ways (its spans square
    to its axis along `p1` and `p2`), its centre's positions along them, and `round_d` None when the two spans agree
    (a round hole: its centre the spans' middles), else the round part's diameter with its centre on the round
    part's axis (D1: a teardrop on FDM)."""
    n = m.axis("pilot")
    p1, p2 = perpendiculars(n)
    (a1, b1), (a2, b2) = (tuple(q.value for q in m.span("pilot", p)) for p in (p1, p2))
    if abs((b1 - a1) - (b2 - a2)) <= _ROUND:
        return b1 - a1, b2 - a2, n, (p1, p2), ((a1 + b1) / 2, (a2 + b2) / 2), None
    d, centre = m.round_wall("pilot")
    c = xyz(centre)
    return b1 - a1, b2 - a2, n, (p1, p2), (dot(c, p1), dot(c, p2)), d.value
```

  `pilot_fit`: when `round_d` is None, as today. Otherwise the hole must hold the boss's circle every way, `c1 − a1`, `b1 − c1`, `c2 − a2`, `b2 − c2` each ≥ round_d/2 − 1e-6 (else `Outcome(False, f"{mm_text(d1)} by {mm_text(d2)} across: not round", want)`: a D or a slot); then the round part is the measured diameter: `measured = f"{Quantity(round(round_d, 6), 'length')} (a teardrop's round part, its point outside the boss)"`, ok when within `lo` to `hi`. `bolt_square` takes `(c1, c2)` from `_pilot` as today: for a teardrop they are the round part's centre. A `round_wall` that is `not-measurable` (a slot) reads "not round" too: catch `CardError` there and return that outcome. The rule's text gains "(on FDM a teardrop: its round part measured, its point outside the boss)" after "round".

- [ ] **Step 6: Run the tests:** `uv run pytest tests/cards/test_nema_motor.py tests/test_cards_sources.py tests/cards/test_card_cli.py tests/parts/test_data.py -q`. Expected: all pass.

- [ ] **Step 7: Commit:**

```bash
git add src/aicad/cards/nema_motor.py src/aicad/cards/_core.py src/aicad/kernel/cards.py tests/cards/test_nema_motor.py
git commit -m "D1 Task 3: the nema_motor card's shaft length, flat and across-flats (MOONS), shared with aicad.parts; a teardropped pilot measured by its round part

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 4: Nut traps: `hole.nut_trap`, `[fits] nut`, and `screw_fits` into a nut

**Files:**
- Modify: `src/aicad/profile.py` (`Profile.nut_allowance` after `thread_clearance` :92-95; `__post_init__` :101-119; `_KNOWN_PRINTER_KEYS` :179-181; `_bad_nut_allowance` after `_bad_thread_clearance` :234-240; `[fits] nut` in `load_profile` :397-421; the module docstring's `[fits]` paragraph :12-17), `src/aicad/hole/spec.py` (`SHAPES` :30, `ALLOWANCES` :27, `HoleSpec` fields :126-137, `resolve` :174-202, `note_profile_reads` :243-250), `src/aicad/hole/make.py` (`nut_trap` after `insert` :228-240), `src/aicad/hole/__init__.py` (exports `nut_trap`), `src/aicad/hole/checks.py` (`nut_geometry`), `src/aicad/hole/help.py` (`holes_text`: a nut-trap section), `src/aicad/core/features.py` (`Holes.ROLES` :160, `role_names` :223-226, `__init__`'s `note_profile_reads` call :184), `src/aicad/kernel/ops.py` (`DERIVED_ROLES["holes"]` :64), `src/aicad/kernel/holes.py` (`is_clip` :41-43; `nut_trap_tool`; `spec_holes`' tool choice :89-92), `src/aicad/checks.py` (`screw_fits`: `"nut_trap"` among the into purposes :350-366, its docstring), `src/aicad/kernel/hole_checks.py` (`measure_screw_fits` :450-510: the nut branch, `_nut_fits`).
- Create: `tests/holes/test_nut_trap.py`.
- Modify tests: `tests/test_profile.py:287` (the unknown-key message lists `nut`: the new key).

**Interfaces:**
- *Consumes:* `hole.clearance` (the bore), `Bolt.nut_af`, `Bolt.nut_h`, `Bolt.pitch`; `kernel.holes._toward`, `_section`, `_revolved_tool`, `_prism`, `_fuse_tools`, `_overlapping_groups`, `compound`, `CLIP`, `CLIP_BRIDGE_MAX`; `kernel.sketch._line`; `hole_checks._paired`, `_off_axis`, `_world`, `hole_axes`, `bearing_depth`, `fitting_length`, `COAXIAL`, `PARALLEL`.
- *Produces:*
  - `Profile.nut_allowance` (`[fits] nut`, default 0.3mm, ≥ 0); `note_profile_reads(profile=None, *, thread=False, nut=False)`.
  - `Segment("hex", d=<across flats>, length, role="pocket", allowance="nut")`; `ResolvedSegment` shape `"hex"`.
  - `hole.nut_trap(screw, depth=None, slot=None, roof="bridge", inset=None, fit="normal") -> HoleSpec`: purpose `"nut_trap"`, `item` the screw, `fit` the bore's, segments `[bore to the pocket (inset)] + pocket + bore`, `.slot`, `.roof`, `.inset`; refusals `bad-hole` (a depth under the nut's height, a bad slot or roof, `inset` without `slot`, `slot` without `inset`) and `unknown-hardware` (not a screw).
  - `Holes` roles `pocket` (the hex's sides, floor and, with `roof="bridge"`, the bridge's faces) and `slot` (the drop-in slot), present on a nut trap only.
  - `kernel.holes.nut_trap_tool(feature, f, centre, segments, blind, index, resolved, direction, layer) -> TaggedShape`.
  - `hole.checks.nut_geometry(spec) -> (inset, depth, nut_h, pitch)` (mm floats).
  - `screw_fits(screw, length, through=..., into=<a nut trap>)`: passes when the tip reaches one pitch past the nut's far face (and, into a blind trap, not past the bore's end).

- [ ] **Step 1: Write the failing tests.** `tests/holes/test_nut_trap.py`:

```python
"""Nut traps (D1 Task 4, spec §2, §9 criteria 1 and 2): the pocket is ISO 4032's across-flats + [fits] nut (M3:
5.5 + 0.3), the nut's thickness + 0.5mm deep, the screw's clearance bore through; a drop-in slot; the one-layer
bridge where the pocket's floor is a ceiling in the print; flats-up across a horizontal FDM axis; screw_fits
through the nut, either way round."""
import math

import pytest

from aicad import (M3, M3_HEATSET, M4, Assembly, Box, Holes, Part, build, hole, mm, screw_fits, xyz)
from aicad.hole import HoleError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, volume
from aicad.profile import Profile, load_profile

FDM, NONE = Profile(process="fdm"), Profile()


def _extent(faces) -> tuple:
    """The box round a face set's faces (x0, y0, z0, x1, y1, z1), to 1e-3mm."""
    boxes = [bounds(key.face) for key in faces.keys]
    return tuple(round(min(b[i] for b in boxes) if i < 3 else max(b[i] for b in boxes), 3) for i in range(6))


def sizes(spec, profile):
    return [(s.shape, round(s.d, 6), None if s.length is None else round(s.length, 6), s.role)
            for s in spec.resolve(profile.process, profile).segments]


def test_the_m3_pocket_is_5_5_plus_0_3():
    """Spec §9.1: the M3 nut trap pocket: 5.5 + 0.3; 2.4 + 0.5 deep; the clearance bore through."""
    spec = hole.nut_trap(M3)
    assert spec.purpose == "nut_trap" and spec.item is M3 and spec.roof == "bridge" and spec.slot is None
    assert sizes(spec, FDM) == [("hex", 5.8, 2.9, "pocket"), ("circle", 3.6, None, "wall")]
    assert sizes(spec, NONE) == [("hex", 5.8, 2.9, "pocket"), ("circle", 3.4, None, "wall")]  # [fits] nut: any process
    assert str(spec) == "hole.nut_trap(M3)" and spec.depth is None


def test_depth_slot_inset_and_the_profiles_allowance():
    spec = hole.nut_trap(M4, depth=4 * mm, slot="+v", inset=6 * mm)
    assert sizes(spec, FDM) == [("circle", 4.7, 6.0, "wall"), ("hex", 7.3, 4.0, "pocket"), ("circle", 4.7, None, "wall")]
    assert spec.slot == "+v" and spec.inset == 6 * mm
    loose = Profile(process="fdm", nut_allowance=0.4 * mm)
    assert sizes(hole.nut_trap(M3), loose)[0] == ("hex", 5.9, 2.9, "pocket")
    text = hole.nut_trap(M3).explain("fdm", FDM)
    assert "[fits] nut" in text and "= 5.8mm" in text and "ISO 4032" in text and "bridge" in text


def test_fits_nut_reads_from_project_toml(tmp_path):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n[fits]\nnut = "0.4mm"\n')
    assert load_profile(tmp_path / "project.toml").nut_allowance == 0.4 * mm
    (tmp_path / "project.toml").write_text('[fits]\nnut = "-0.1mm"\n')
    from aicad.profile import ProfileError

    with pytest.raises(ProfileError) as exc:
        load_profile(tmp_path / "project.toml")
    assert "fits.nut" in str(exc.value)


@pytest.mark.parametrize("call, words", [
    (lambda: hole.nut_trap(M3, depth=2 * mm), "shallower than the nut"),
    (lambda: hole.nut_trap(M3, slot="up"), "slot is '+u', '-u', '+v' or '-v'"),
    (lambda: hole.nut_trap(M3, slot="+v"), "give inset="),
    (lambda: hole.nut_trap(M3, inset=3 * mm), "inset= is for a slotted trap"),
    (lambda: hole.nut_trap(M3, roof="sacrificial"), "roof is 'bridge' or None"),
])
def test_the_refusals_are_bad_hole(call, words):
    with pytest.raises(HoleError) as exc:
        call()
    assert exc.value.code == "bad-hole" and words in exc.value.message, exc.value.message


class Plate(Part):
    """A 40 x 40 x 6mm plate, z -6..0, an M3 nut trap at its centre drilled from `face` ("top" or "bottom")."""

    process = "fdm"
    face = "top"
    roof = "bridge"

    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm)
        self.trap = Holes(hole.nut_trap(M3, roof=self.roof)).through(getattr(self.slab, self.face))


def test_the_pocket_is_a_hex_flats_on_v_from_the_top():
    p = Plate()
    built = evaluate(p)
    x0, y0, z0, x1, y1, z1 = _extent(built.faces(p.trap.pocket))
    assert (y0, y1) == (-2.9, 2.9)  # across flats 5.8, a flat facing +v
    assert (x0, x1) == (-3.349, 3.349)  # across corners 5.8 / cos 30deg
    assert (z0, z1) == (-2.9, 0.0)


def test_the_bridge_where_the_floor_is_a_ceiling():
    """Spec §2: roof="bridge" leaves a one-layer bridge over the screw hole when the pocket's floor prints as a
    ceiling (drilled up from the bed face); from the top it adds nothing; roof=None never."""
    up = {roof: volume(evaluate(type("P", (Plate,), {"face": "bottom", "roof": roof})()).body.shape)
          for roof in ("bridge", None)}
    assert up["bridge"] - up[None] == pytest.approx(math.pi * 1.8 ** 2 * 0.2, rel=1e-6)  # Ø3.6, one 0.2mm layer
    down = {roof: volume(evaluate(type("P", (Plate,), {"roof": roof})()).body.shape) for roof in ("bridge", None)}
    assert down["bridge"] == pytest.approx(down[None], rel=1e-9)


class Wall(Part):
    """A 30mm-tall upright wall (its face square to y) with an M3 nut trap through it, axis horizontal on FDM."""

    process = "fdm"

    def build(self):
        self.wall = Box(30 * mm, 8 * mm, 30 * mm)
        self.trap = Holes(hole.nut_trap(M3), at=[xyz(x=0 * mm, z=15 * mm)]).through(self.wall.front)


def test_flats_up_across_a_horizontal_axis_prints_with_no_overhang_warning():
    result = build(Wall(), FDM)
    assert result.ok and not [d for d in result.diagnostics if d.code == "potential-overhang"], \
        [(d.code, d.message) for d in result.diagnostics]
    p = Wall()
    built = evaluate(p)
    x0, _, z0, x1, _, z1 = _extent(built.faces(p.trap.pocket))
    assert (z0, z1) == (12.1, 17.9)  # a flat on top: 5.8 across, centred on z = 15
    assert (x0, x1) == (-3.349, 3.349)


class Captive(Part):
    """A 20mm block, an M3 trap from its left face, the pocket inset 6mm, its slot dropping in from +v."""

    process = "fdm"

    def build(self):
        self.block = Box(20 * mm, 20 * mm, 20 * mm)
        self.trap = Holes(hole.nut_trap(M3, slot="+v", inset=6 * mm), at=[xyz(y=0 * mm, z=10 * mm)]).through(
            self.block.left)


def test_a_slotted_trap_is_buried_and_opens_to_the_side():
    p = Captive()
    built = evaluate(p)
    assert built.faces(p.trap.slot).keys and built.faces(p.trap.pocket).keys
    x0, *_ = _extent(built.faces(p.trap.pocket))
    assert x0 == -4.0  # the pocket starts 6mm in from the left face (x = -10)


# --- screw_fits into a nut (spec §2, §9.2) --------------------------------------------------------------------------


def stack(length, face="top"):
    class Wing(Part):
        process = "fdm"

        def build(self):
            self.slab = Box(40 * mm, 40 * mm, 6 * mm)
            self.screw = Holes(hole.clearance(M3)).through(self.slab.top)

    class Joint(Assembly):
        def build(self):
            self.base = type("B", (Plate,), {"face": face})()
            self.wing = Wing()

        def checks(self):
            yield screw_fits(M3, length * mm, through=self.wing.screw, into=self.base.trap)

    [check] = build(Joint()).checks
    return check


def test_a_screw_through_the_nut_passes_and_one_short_fails():
    """Spec §9.2: a nut-trap screw passes and fails screw_fits. The wing is 6mm, the nut 2.4mm under it: an
    M3x10 reaches 1.6mm past the nut, an M3x8 does not reach past it."""
    ok = stack(10)
    assert ok.status == "pass" and "M3x10 reaches 1.6mm past the nut" in ok.message, ok.message
    short = stack(8)
    assert short.status == "fail" and "M3x8 reaches only -0.4mm past the nut" in short.message
    assert "M3x10" in short.message


def test_a_trap_drilled_from_the_far_side_holds_the_nut_at_its_floor():
    """The trap opens on the plate's underside: the nut bears on the pocket's floor, 3.1mm into the plate."""
    assert stack(12, face="bottom").status == "pass"
    far = stack(10, face="bottom")
    assert far.status == "fail" and "M3x12" in far.message, far.message


def test_screw_fits_refuses_a_trap_for_another_screw():
    from aicad.core.graph import ModelError

    class P(Part):
        def build(self):
            self.slab = Box(20 * mm, 20 * mm, 6 * mm)
            self.trap = Holes(hole.nut_trap(M4)).through(self.slab.top)

    with pytest.raises(ModelError) as exc:
        screw_fits(M3, 10 * mm, through=Holes(hole.clearance(M3)), into=P().record().trap)
    assert exc.value.code == "bad-check-args"
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/holes/test_nut_trap.py -q` gives `AttributeError: module 'aicad.hole' has no attribute 'nut_trap'`.

- [ ] **Step 3: `[fits] nut`.** In `Profile`, after `thread_clearance`:

```python
    # `[fits] nut` (D1): the play a nut pocket (`hole.nut_trap`) adds to the ISO 4032 nut's across-flats, in all, on
    # every process (BOSL2's 2·$slop, NopSCADlib, the research's 0.3 to 0.4mm). Not in `fits`, whose keys are fit()
    # modes.
    nut_allowance: Quantity = 0.3 * mm
```

  `_bad_nut_allowance(allowance)` mirrors `_bad_thread_clearance` ("a nut pocket's play is 0mm or more (0.3mm suits FDM), got ..."); `__post_init__` checks it at `fits.nut`; `_KNOWN_PRINTER_KEYS` excludes `"nut_allowance"`; `load_profile`'s `[fits]` loop reads `nut` into `kwargs["nut_allowance"]` as it reads `thread`, and the unknown-key list becomes `sorted([*defaults, "gear_backlash", "hole", "nut", "thread"])`. Edit `tests/test_profile.py:287` to `"unknown key (keys: clearance, close, gear_backlash, hole, nut, press, thread)"` (reason: the new `[fits] nut` key, spec §2).

- [ ] **Step 4: The spec.** In `hole/spec.py`: `SHAPES = ("circle", "d", "cone", "hex")`, `ALLOWANCES = ("hole", "none", "nut", *BORE_FITS)`; the `Segment` docstring gains "a `"hex"`, a hexagon `d` across its flats (a nut's pocket)". `HoleSpec` gains `slot: str | None = None`, `roof: str | None = None`, `inset: Quantity | None = None` (a nut trap's; documented). In `resolve`, the allowance is read so:

```python
        for s in self.segments:
            if s.allowance == "nut":  # D1: a nut pocket's play, on every process
                add, why = p.nut_allowance.value, "[fits] nut (a nut pocket's play, every process)"
            else:
                add, why = _fdm_allowance(s, p) if fdm else (0.0, f"{process}: nominal, no allowance")
```

  and before the sources, for a nut trap:

```python
        if self.purpose == "nut_trap":
            down = "the hole drilled along the print direction (the pocket's floor a ceiling)"
            lines.append(f"  roof: {'a one-layer bridge over the bore where ' + down if self.roof else 'open'}")
            lines.append("  hex: a flat toward the print direction across a horizontal FDM axis (a short bridge), "
                         "else flats along " + (f"the slot ({self.slot})" if self.slot else "the face's u"))
            if self.slot:
                lines.append(f"  slot: toward {self.slot} out of the part, the pocket's across-flats wide, "
                             f"inset {mm_text(self.inset.value)}")
```

  `note_profile_reads(profile=None, *, thread=False, nut=False)` also reads `p.nut_allowance` and `p.layer_height` with `nut`; `Holes.__init__` (features.py:184) passes `nut=diameter.purpose == "nut_trap"`.

- [ ] **Step 5: The constructor.** In `hole/make.py`:

```python
SLOTS = ("+u", "-u", "+v", "-v")
ROOFS = ("bridge", None)
NUT_DEPTH = 0.5 * mm  # the pocket over the nut's thickness (NopSCADlib's M3 3mm for a 2.4mm nut)
ISO_4032 = ("ISO 4032 hex nuts, across flats and height (BOSL2's table, screws.scad): "
            "https://raw.githubusercontent.com/BelfrySCAD/BOSL2/master/screws.scad")
NUT_PLAY = ("a nut pocket 0.3 to 0.4mm over the nut's across-flats in all (BOSL2's 2·$slop; the EEVblog thread): "
            "https://www.eevblog.com/forum/3d-printing/i-am-nuts-a-nutty-question/msg4366915")
NUT_DEEP = ("a trap the nut's thickness + about 0.5mm deep (NopSCADlib's nut traps): "
            "https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/nuts.scad")
SUPPORTED = ("a one-layer sacrificial bridge over the screw hole, drilled out after printing (NopSCADlib's "
             "nut_trap(supported=true)): https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/nut.scad")


def nut_trap(screw: Bolt, depth: Quantity | None = None, slot: str | None = None, roof: str | None = "bridge",
             inset: Quantity | None = None, fit: str = "normal") -> HoleSpec:
    """A pocket for the screw's ISO 4032 nut and the screw's clearance bore through (D1 spec §2): the pocket the
    nut's across-flats + `[fits] nut` (0.3mm), `depth` deep (the nut's thickness + 0.5mm); across a horizontal FDM
    axis a flat faces the print direction (a short bridge). `slot="+u"|"-u"|"+v"|"-v"` (the drilled face's frame)
    adds a drop-in slot from the pocket out of the part, for a captive nut, its pocket `inset` below the face (the
    bore runs to it). `roof="bridge"` leaves one layer over the bore where the pocket's floor prints as a ceiling
    (the hole drilled along the print direction); `None` leaves it open. `screw_fits(..., into=)` takes it."""
    source = caller_source()
    bolt = _bolt(screw, "hole.nut_trap", source)
    who = _name(bolt)
    if depth is None:
        depth = bolt.nut_h + NUT_DEPTH
    else:
        depth = require(depth, "length", "hole.nut_trap depth", source)
        if depth.value < bolt.nut_h.value - 1e-9:
            raise HoleError(f"hole.nut_trap depth {depth} is shallower than the nut ({who}'s ISO 4032 nut is "
                            f"{bolt.nut_h} thick): leave depth out for {bolt.nut_h + NUT_DEPTH}", source=source)
    if slot is not None and slot not in SLOTS:
        raise HoleError(f"hole.nut_trap slot is '+u', '-u', '+v' or '-v' (the drilled face's frame), got "
                        f"{value_text(slot)}", source=source)
    if roof not in ROOFS:
        raise HoleError(f"hole.nut_trap roof is 'bridge' or None, got {value_text(roof)}", source=source)
    if slot is not None and inset is None:
        raise HoleError("a slotted nut trap is a captive nut, buried: give inset=, how far below the face its pocket "
                        "starts (the bore runs to it)", source=source)
    if slot is None and inset is not None:
        raise HoleError("hole.nut_trap inset= is for a slotted trap: an unslotted buried pocket cannot take its nut; "
                        "give slot=, or drop inset", source=source)
    bore = clearance(bolt, fit)
    wall = bore.segments[-1]
    head = ()
    if inset is not None:
        inset = require(inset, "length", "hole.nut_trap inset", source)
        if not inset.value > 0:
            raise HoleError(f"hole.nut_trap inset must be positive, got {inset}", source=source)
        head = (Segment("circle", wall.d, inset, label=f"bore to the pocket ({who})", note=wall.note),)
    pocket = Segment("hex", bolt.nut_af, depth, role="pocket", allowance="nut",
                     label=f"pocket ({who}'s ISO 4032 nut, {bolt.nut_af} across flats, {depth} deep)",
                     note=f"the nut {bolt.nut_af} across flats")
    sources = (ISO_4032, NUT_PLAY, NUT_DEEP, *bore.sources, *((SUPPORTED,) if roof else ()))
    call = (f"hole.nut_trap({who}" + (f", depth={_py(depth)}" if depth != bolt.nut_h + NUT_DEPTH else "")
            + (f", slot={slot!r}" if slot else "") + (", roof=None" if roof is None else "")
            + (f", inset={_py(inset)}" if inset is not None else "") + (f", fit={fit!r}" if fit != "normal" else "")
            + ")")
    return HoleSpec("nut_trap", bolt, bore.fit, (*head, pocket, wall), sources=sources, call=call, slot=slot,
                    roof=roof, inset=inset)
```

  `aicad/hole/__init__.py` exports `nut_trap`. `hole/help.py`'s `holes_text()` gains a block: "hole.nut_trap(M3) ... a hex pocket 5.5 + [fits] nut 0.3mm across flats, the nut's thickness + 0.5mm deep, M3's clearance bore through; slot="+v", inset=6*mm for a captive nut; roof="bridge" (default) leaves one layer over the bore where the pocket's floor prints as a ceiling; screw_fits(M3, 10*mm, through=..., into=self.base.trap) checks the screw reaches a pitch past the nut".

- [ ] **Step 6: The roles.** `Holes.ROLES = ("wall", "bottom", "start", "seat", "pocket", "slot")`; `role_names`:

```python
    def role_names(self) -> list[str]:
        """`ROLES`: `seat` only for a seated spec hole (M6a), `pocket` for a nut trap and `slot` for a slotted one
        (D1): a diameter hole's are today's."""
        spec = self.spec
        has = {s.role for s in spec.segments} if spec is not None else set()
        trap = spec is not None and spec.purpose == "nut_trap"
        keep = {"seat": "seat" in has, "pocket": trap, "slot": trap and spec.slot is not None}
        return [role for role in type(self).ROLES if keep.get(role, True)]
```

  `DERIVED_ROLES["holes"]` gains `"pocket", "slot"`; `kernel/holes.py`'s `is_clip` reads `tag.role in ("wall", "pocket")`.

- [ ] **Step 7: The tool.** In `kernel/holes.py`, `spec_holes`' choice (:89-92) becomes:

```python
            if feature.spec.purpose == "nut_trap":
                tool = nut_trap_tool(feature, f, centre, segments, blind, i, resolved, direction,
                                     profile.layer_height.value)
            elif outline.toward is not None:
                tool = _prism_tool(feature, f, centre, segments, blind, i, outline)
            else:
                tool = _revolved_tool(feature, f, centre, segments, blind, i)
```

  and, after `_prism_tool`:

```python
def nut_trap_tool(feature, f: Frame, centre: Vec, segments: list, blind: bool, index, resolved, direction,
                  layer: float) -> TaggedShape:
    """A nut trap's tool (D1): the bore to a buried pocket (`inset`), the hex pocket, a slot out of the part, and
    the clearance bore on through, along −n from `centre`. The hex turns a flat toward the print direction across a
    horizontal FDM axis (that roof keyed `CLIP` up to `CLIP_BRIDGE_MAX`: a short bridge), else two flats run along
    the slot or the face's u (a slot first: the nut slides in along two flats, the slot its roof). With
    `roof="bridge"` and the hole drilled along the print direction, the bore starts one `layer` above the pocket's
    floor."""
    spec = feature.spec
    *head, pocket, bore = segments
    axis = tuple(-c for c in f.n)
    inset = head[0].length if head else 0.0
    toward = _toward(f, direction) if resolved.process == "fdm" else None
    if spec.slot is not None:  # two flats along the slot, so the nut slides in: the slot is its roof
        su, sv = {"+u": (1, 0), "-u": (-1, 0), "+v": (0, 1), "-v": (0, -1)}[spec.slot]
        theta = math.atan2(sv, su) + math.pi / 2
    elif toward is not None:  # a flat toward the print direction: a short bridge
        theta = math.atan2(toward[1], toward[0])
    else:
        theta = math.pi / 2
    at = tuple(c + inset * a for c, a in zip(centre, axis))
    frame = Frame(at, f.u, f.v, f.n)
    apothem = pocket.d / 2
    corner = apothem / math.cos(math.pi / 6)
    points = [(corner * math.cos(theta - math.pi / 6 + k * math.pi / 3), corner * math.sin(theta - math.pi / 6 +
               k * math.pi / 3)) for k in range(6)]
    keyed = [(f"p{k}", _line(frame, points[k], points[(k + 1) % 6])) for k in range(6)]
    # flat k (vertices k to k + 1) faces theta + k·60deg: the one facing the print direction is a short bridge
    up = None if toward is None else math.atan2(toward[1], toward[0])
    roof = next((f"p{k}" for k in range(6) if up is not None and math.cos(theta + k * math.pi / 3 - up) > 0.99
                 and pocket.d <= CLIP_BRIDGE_MAX + 1e-9), None)
    shape, roles = _prism(feature, _section(frame, keyed, feature), tuple(-c * pocket.length for c in f.n), None,
                          "hole")
    faces = {}
    for key, tag in roles.items():
        if tag.role == "start" and not head:
            faces[key] = frozenset({Tag(feature, "start", index=index)})
        else:
            clip = CLIP if tag.role == "side" and tag.key == roof else None
            faces[key] = frozenset({Tag(feature, "pocket", key=clip, index=index)})
    tools = [TaggedShape(shape, TagTable(faces))]
    if head:
        tools.append(_revolved_tool(feature, f, centre, [dataclasses.replace(head[0], length=inset +
                                                                             pocket.length / 2)], False, index))
    if spec.slot is not None:
        tools.append(_slot_tool(feature, frame, spec.slot, pocket, index))
    up = _unit(direction)
    gap = layer if spec.roof == "bridge" and _dot(axis, up) > math.cos(math.radians(1.0)) else 0.0
    start = tuple(c + (inset + pocket.length + gap) * a for c, a in zip(centre, axis))
    rest = dataclasses.replace(bore, length=bore.length - gap)
    tools.append(_revolved_tool(feature, f, start, [rest], blind, index))
    return compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])


def _slot_tool(feature, frame: Frame, slot: str, pocket, index) -> TaggedShape:
    """A nut trap's drop-in slot: the pocket's across-flats wide, its depth deep, from the pocket's centre out
    along `slot` far past the part (`SLOT_RUN`); every face tagged `slot`."""
    su, sv = {"+u": (1, 0), "-u": (-1, 0), "+v": (0, 1), "-v": (0, -1)}[slot]
    w = pocket.d / 2
    pu, pv = -sv, su
    corners = [(pu * w, pv * w), (pu * w + su * SLOT_RUN, pv * w + sv * SLOT_RUN),
               (-pu * w + su * SLOT_RUN, -pv * w + sv * SLOT_RUN), (-pu * w, -pv * w)]
    keyed = [(f"s{k}", _line(frame, corners[k], corners[(k + 1) % 4])) for k in range(4)]
    shape, roles = _prism(feature, _section(frame, keyed, feature), tuple(-c * pocket.length for c in frame.n), None,
                          "hole")
    return TaggedShape(shape, TagTable({k: frozenset({Tag(feature, "slot", index=index)}) for k in roles}))
```

  with `SLOT_RUN = 1000.0  # mm: a slot runs out of any part aicad builds` beside `CLIP`, and `from aicad.kernel.sketch import _line` already imported. Faces a fused tool leaves in the body keep their tags through `_fuse_tools`' history (as overlapping hole tools' walls do). If the pocket's prism and the bore's revolve share a face exactly (`gap` 0) and the fuse leaves a seam, the roles still read: a nut trap's tests pin the faces.

- [ ] **Step 8: `screw_fits` into a nut.** In `checks.py`' `screw_fits`, the into purposes become `("insert", "pilot", "tapped", "nut_trap")` and the docstring adds: "a `hole.nut_trap` (D1): the screw must reach one pitch past the nut's far face and, into a blind trap, not past its bore's end". In `hole/checks.py`:

```python
def nut_geometry(spec) -> tuple[float, float, float, float]:
    """A nut trap's `(inset, pocket depth, nut height, pitch)` in mm (D1): where its pocket lies along the hole from
    its mouth, and the nut it holds (its screw's ISO 4032 nut; a screw with no pitch reaches past by 0)."""
    pocket = next(s for s in spec.segments if s.shape == "hex")
    inset = spec.inset.value if spec.inset is not None else 0.0
    pitch = spec.item.pitch.value if spec.item.pitch is not None else 0.0
    return inset, pocket.length.value, spec.item.nut_h.value, pitch
```

  In `kernel/hole_checks.py`'s `measure_screw_fits`, after the count check (:461-464; that message gains `ADDRESSING` in Task 8): `if into.spec.purpose == "nut_trap": return _nut_fits(node, decl, t_holes, i_holes, t_built)`, and:

```python
def _nut_fits(node: Built, decl, t_holes: list, i_holes: list, t_built: Built) -> Outcome:
    """`screw_fits` into a nut trap (D1 Decision 16): each pair coaxial and parallel, either way round; the nut
    pulled toward the head, at the pocket's near end (a trap drilled the screw's way) or its floor (one drilled from
    the far side); the tip one pitch past the nut's far face and, into a blind trap, not past the bore's end."""
    through, into, screw = decl.through, decl.into, decl.screw
    inset, depth, nut_h, pitch = nut_geometry(into.spec)
    bear, length, size = bearing_depth(through.spec, screw), decl.length.value, size_name(screw)
    worst = None
    for (tp, td, ta), (ip, idir, ia) in _paired(t_holes, i_holes):
        cos = sum(x * y for x, y in zip(td, idir))
        if abs(cos) < PARALLEL:
            return Outcome(FAIL, f"{ta.name(through)} and {ia.name(into)} are not parallel: the screw cannot pass "
                                 "straight from one into the other", None, None, ip)
        off = _off_axis(tp, td, ip)
        if off > COAXIAL + 1e-9:
            return Outcome(FAIL, f"{ta.name(through)} is {off:.2f}mm off-axis from {ia.name(into)} (at most "
                                 f"{COAXIAL:g}mm); move {t_built.part.path} by {_shown(_move(node, tp, td, ip))} "
                                 "to line them up", round(off, 6) * mm, Bound("<=", COAXIAL * mm), ip)
        along = sum((i - t) * d for i, t, d in zip(ip, tp, td))
        n0 = along + inset if cos > 0 else along - inset - depth
        if n0 < -1e-6:
            return Outcome(FAIL, f"the nut's pocket in {ia.name(into)} starts {-n0:.2f}mm before the through hole "
                                 f"{ta.name(through)}: a screw passes through= first, then the nut", None, None, ip)
        grip = bear + n0 + nut_h  # from the head's bearing face to the nut's far face, as a screw's length counts
        past = length - grip
        room = (along + into.depth - n0 - nut_h) if cos > 0 and into.depth is not None else None
        margin = min(past - pitch, (room - past) if room is not None else math.inf)
        if worst is None or margin < worst[0]:
            worst = (margin, past, grip, room, ip, f"{ta.name(through)} into {ia.name(into)}")
    margin, past, grip, room, where, pair = worst
    expected = Bound(">=", pitch * mm)
    if margin >= -1e-6:
        return Outcome(PASS, f"{size}x{length:g} reaches {past:.1f}mm past the nut in {into.path} (needs one pitch, "
                             f"{pitch:g}mm)", round(past, 6) * mm, expected, where)
    best = fitting_length(screw, grip, pitch, room)
    fix = f"; {size}x{best:g} reaches {best - grip:.1f}mm past it" if best is not None else ""
    if past < pitch - 1e-6:
        return Outcome(FAIL, f"{size}x{length:g} reaches only {past:.1f}mm past the nut in {into.path} (needs one "
                             f"pitch, {pitch:g}mm){fix}", round(past, 6) * mm, expected, where)
    return Outcome(FAIL, f"{size}x{length:g} runs {past - room:.1f}mm into the blind trap's floor in {into.path}{fix}",
                   round(past, 6) * mm, expected, where)
```

  (`nut_geometry` joins `hole_checks`' import from `aicad.hole.checks`.) `_holder` names "the into hole" as before.

- [ ] **Step 9: Run the tests:** `uv run pytest tests/holes/test_nut_trap.py tests/holes/test_spec.py tests/holes/test_kernel.py tests/holes/test_screw_fits.py tests/holes/test_roles_listing.py tests/test_profile.py tests/test_reference.py -q`. Expected: all pass. A seam left between the hex prism and the bore (a fused tool's face split where they meet), or any OCCT boolean that misreads the slot or the bridge, gets an `OCCT-046` entry in `docs/superpowers/occt-issues.md` with its guard, in this commit.

- [ ] **Step 10: Commit:**

```bash
git add src/aicad/profile.py src/aicad/hole src/aicad/core/features.py src/aicad/kernel/ops.py src/aicad/kernel/holes.py \
  src/aicad/checks.py src/aicad/kernel/hole_checks.py tests/holes/test_nut_trap.py tests/test_profile.py
git commit -m "D1 Task 4: hole.nut_trap (ISO 4032 + [fits] nut, nut + 0.5mm deep, slot, inset, a one-layer bridge, flats-up), screw_fits into a nut

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Bearing bores: linear bearings, ball bearings and a shoulder

**Files:**
- Modify: `src/aicad/hole/make.py` (`bore` :243-267), `src/aicad/hole/help.py` (the bore line), `src/aicad/catalog/__init__.py` (`fit()` :556-571: a linear bearing's `od` too).
- Create: `tests/holes/test_bearing_bore.py`.

**Interfaces:**
- *Consumes:* Task 1's `LinearBearingSpec`, `BallBearingSpec`, `BALL_BEARINGS`; Task 2's `LinearBearing`, `BallBearing` parts (`.spec`); `CheckSpec("under seat")` and `measure_hole_check`'s under-seat reading (kernel/hole_checks.py:242-246, unchanged).
- *Produces:* `hole.bore(item, fit="snug", shoulder=None) -> HoleSpec`: `item` a `Shaft`, a catalog `Bearing` (a `BallBearingSpec` too), a `LinearBearingSpec`, an `aicad.parts` `LinearBearing`/`BallBearing` part (its `.spec`), or a diameter; `shoulder=True` (the item's lip) or a length (the lip's diameter): segments `[seat (the od + fit, as deep as the bearing is long), lip (+ [fits] hole, through)]`, checks `(under seat,)`. `fit(LM8UU, "press")` is the od + the profile's press allowance.

- [ ] **Step 1: Write the failing tests.** `tests/holes/test_bearing_bore.py`:

```python
"""Bearing bores (D1 Task 5, spec §2, §9.2): hole.bore takes linear bearings and aicad.parts' ball bearings; press
is the FDM bore table's 0.1mm; shoulder= leaves a retaining lip at the far end, which brings its under-seat check."""
import pytest

from aicad import BEARING_608, Cylinder, Holes, Part, build, hole, min_wall, mm
from aicad.hole import HoleError
from aicad.parts import LM8UU, LinearBearing, ball_bearing
from aicad.profile import Profile

FDM = Profile(process="fdm")


def sizes(spec, process="fdm"):
    return [(s.shape, round(s.d, 6), None if s.length is None else round(s.length, 6), s.role)
            for s in spec.resolve(process, FDM if process == "fdm" else Profile()).segments]


def test_an_lm8uu_press_bore():
    assert sizes(hole.bore(LM8UU, fit="press")) == [("circle", 15.1, None, "wall")]
    assert sizes(hole.bore(LinearBearing("LM8UU"), fit="press")) == [("circle", 15.1, None, "wall")]
    assert sizes(hole.bore(LM8UU, fit="press"), "cnc") == [("circle", 15.0, None, "wall")]


def test_a_shoulder_leaves_a_lip():
    spec = hole.bore(LM8UU, fit="press", shoulder=True)
    assert sizes(spec) == [("circle", 15.1, 24.0, "seat"), ("circle", 11.7, None, "wall")]  # lip 11.5 typical + 0.2
    assert [c.kind for c in spec.checks] == ["under seat"] and str(spec) == 'hole.bore(LM8UU, fit="press", shoulder=True)'
    assert sizes(hole.bore(ball_bearing("608"), fit="press", shoulder=True)) == [
        ("circle", 22.1, 7.0, "seat"), ("circle", 20.2, None, "wall")]  # NSK's Da max 20.0 + [fits] hole
    assert sizes(hole.bore(BEARING_608, fit="press", shoulder=True))[1] == ("circle", 20.2, None, "wall")
    assert sizes(hole.bore(LM8UU, fit="press", shoulder=12 * mm))[1] == ("circle", 12.2, None, "wall")


@pytest.mark.parametrize("call, words", [
    (lambda: hole.bore(8 * mm, shoulder=True), "shoulder= is for a bearing"),
    (lambda: hole.bore(LM8UU, shoulder=16 * mm), "between the bore (8mm) and the outside (15mm)"),
    (lambda: hole.bore(LM8UU, shoulder="yes"), "shoulder= is True or a lip's diameter"),
])
def test_shoulder_refusals(call, words):
    with pytest.raises(HoleError) as exc:
        call()
    assert exc.value.code == "bad-hole" and words in exc.value.message, exc.value.message


class Housing(Part):
    """A Ø25 printed housing, `height` tall, an LM8UU pressed in from the top with a lip at the bottom."""

    process = "fdm"
    height = 26 * mm

    def build(self):
        self.body = Cylinder(12.5 * mm, self.height)
        self.pocket = Holes(hole.bore(LM8UU, fit="press", shoulder=True)).through(self.body.top)

    def checks(self):
        yield min_wall()


@pytest.fixture(scope="module")
def housings():
    return {h: build(type("H", (Housing,), {"height": h * mm})(), FDM) for h in (26, 24.5)}


def test_an_lm8uu_pocket_with_a_shoulder_holds_its_wall_check(housings):
    """Spec §9.2: an LM8UU press pocket with a shoulder builds and holds its wall check."""
    result = housings[26]
    assert result.ok and all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
    under = next(c for c in result.checks if c.name == "pocket: under seat")
    assert "under seat 2mm" in under.message


def test_a_lip_thinner_than_min_wall_fails(housings):
    under = next(c for c in housings[24.5].checks if c.name == "pocket: under seat")
    assert under.status == "fail" and "0.5mm" in under.message
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/holes/test_bearing_bore.py -q` gives `CatalogError: hole.bore: expected a shaft like D_SHAFT_6, a bearing like BEARING_608 or a diameter like 6*mm, got LinearBearingSpec(LM8UU)`.

- [ ] **Step 3: `bore`.** In `hole/make.py`:

```python
LIP_TYPICAL = ("a linear bearing's retaining lip midway between its rod and its outside (typical: no maker gives a "
               "housing shoulder for an LM bushing; the outer sleeve's end bears on it)")


def _bearing_of(item):
    """A bought-in part (`aicad.parts`' LinearBearing or BallBearing) as its spec; anything else as given."""
    from aicad.core.part import Part

    spec = getattr(item, "spec", None) if isinstance(item, Part) else None
    return spec if spec is not None else item


def _lip(item, shoulder, who: str, source) -> tuple[Quantity, str]:
    """The lip's diameter for `shoulder` (True: the item's own; a length: given) and its source."""
    from aicad.parts.data import BALL_BEARINGS, BallBearingSpec, LinearBearingSpec

    if shoulder is True:
        if isinstance(item, LinearBearingSpec):
            return (item.bore + item.od) / 2, LIP_TYPICAL
        if not isinstance(item, BallBearingSpec):  # a catalog Bearing: its aicad.parts twin's shoulders
            item = next((b for b in BALL_BEARINGS.values() if (b.bore, b.od, b.width) == (item.bore, item.od,
                                                                                          item.width)), None)
            if item is None:
                raise HoleError(f"hole.bore {who}: no shoulder data for this bearing; give the lip's diameter, "
                                "shoulder=20*mm", source=source)
        return Quantity(item.housing_shoulder.value, "length"), str(item.housing_shoulder.source)
    lip = require(shoulder, "length", "hole.bore shoulder", source)
    if not item.bore.value < lip.value < item.od.value:
        raise HoleError(f"hole.bore shoulder= lip {lip} must lie between the bore ({item.bore}) and the outside "
                        f"({item.od})", source=source)
    return lip, "the lip's diameter given"


def bore(shaft, fit: str = "snug", shoulder=None) -> HoleSpec:
    """A hole a shaft or bearing fits in (M6a spec §1, D1 §2): a `Shaft` (a D-shaft's flat too), a `Bearing` (its
    OD; `aicad.parts`' ball bearings too), a linear bearing (`LM8UU`, or an `aicad.parts` `LinearBearing`) or a
    diameter (`6*mm`), at `fit` `"press"`, `"snug"` or `"slide"`. On FDM the bore is the shaft plus the fit's own
    allowance (0.1, 0.25, 0.4mm), on the flat too: never smaller than the shaft, so `no_interference` passes.
    Machined, the shaft's nominal size, the fit an ISO 286 class (H7) in the metadata. `shoulder=True` (a bearing's
    own lip: a ball bearing's housing shoulder, NSK's Da max; a linear bearing's, typical) or a lip's diameter leaves
    a retaining lip at the far end: the seat as deep as the bearing is long, the lip through, its thickness checked
    (`under seat`, the profile's min_wall)."""
    from aicad.parts.data import LinearBearingSpec

    source = caller_source()
    if not isinstance(fit, str) or fit not in BORE_FITS:
        raise HoleError(f"hole.bore fit is 'press', 'snug' or 'slide', got {value_text(fit)}", source=source)
    shaft = _bearing_of(shaft)
    bearing = isinstance(shaft, (Bearing, LinearBearingSpec))
    if shoulder is not None and shoulder is not True and not isinstance(shoulder, Quantity):
        raise HoleError(f"hole.bore shoulder= is True or a lip's diameter, got {value_text(shoulder)}", source=source)
    if shoulder is not None and not bearing:
        raise HoleError("hole.bore shoulder= is for a bearing (a ball bearing or a linear bearing): a shaft's or a "
                        "diameter's bore has no lip; drill a smaller Holes() under it", source=source)
    if isinstance(shaft, Shaft):
        d, flat, who, sources = shaft.d, shaft.flat, _name(shaft), (shaft.source, QIDI)
    elif bearing:
        d, flat, who, sources = shaft.od, None, f"{_name(shaft)}'s outside", (QIDI,)
    elif isinstance(shaft, Quantity):
        d = require(shaft, "length", "hole.bore diameter", source)
        if not d.value > 0:
            raise HoleError(f"hole.bore diameter must be positive, got {d}", source=source)
        flat, who, sources = None, _py(d), (QIDI,)
    else:
        raise CatalogError(f"hole.bore: expected a shaft like D_SHAFT_6, a bearing like BEARING_608 or LM8UU, or a "
                           f"diameter like 6*mm, got {value_text(shaft)}", source=source)
    name = _name(shaft) if bearing or isinstance(shaft, Shaft) else who
    call = f"hole.bore({name}" + (f", fit={fit!r}" if fit != "snug" else "") + \
        (", shoulder=True" if shoulder is True else f", shoulder={_py(shoulder)}" if shoulder is not None else "") + ")"
    if shoulder is not None:
        lip, lip_source = _lip(shaft, shoulder, who, source)
        deep = shaft.width
        segments = (Segment("circle", d, deep, role="seat", allowance=fit, label=f"bearing seat ({who}, {fit}, "
                            f"{deep} deep)"),
                    Segment("circle", lip, None, label="shoulder lip", note=f"{lip_source}"))
        return HoleSpec("bore", shaft, fit, segments, checks=(CheckSpec("under seat", why="the lip"),),
                        sources=(*sources, lip_source), call=call.replace("'", '"'))
    segment = Segment("d" if flat is not None else "circle", d, None, flat=flat, allowance=fit,
                      label=f"{'D-bore' if flat is not None else 'bore'} ({who}, {fit})")
    return HoleSpec("bore", shaft, fit, (segment,), sources=sources, call=call)
```

  `_name(item)` already returns `import_name(item) or item.name`; for an `aicad.parts` spec it falls back to `item.name` (`LM8UU`, `608`). The no-shoulder `call` keeps today's spelling (`fit='press'` quoting as before: only the shouldered call is written with double quotes, as the test pins). `LinearBearingSpec.width` (Task 1) is its length, so `deep` reads either kind. In `catalog.fit()`, `isinstance(item, Bearing)` also takes an item with `od` and `bought_in` (`d = item.od`).

- [ ] **Step 4: Run the tests:** `uv run pytest tests/holes/test_bearing_bore.py tests/holes/test_spec.py tests/holes/test_checks.py tests/holes/test_catalog.py -q`. Expected: all pass (`hole.bore`'s existing calls and texts unchanged).

- [ ] **Step 5: Commit:**

```bash
git add src/aicad/hole src/aicad/catalog/__init__.py tests/holes/test_bearing_bore.py
git commit -m "D1 Task 5: hole.bore takes linear bearings and aicad.parts' ball bearings; shoulder= leaves a retaining lip, checked under seat

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 6: Tool reach: `reach(holes, tool=None, room=None, *, at=None)`

**Files:**
- Create: `src/aicad/reach.py` (pure), `src/aicad/kernel/reach.py`, `tests/reach/__init__.py` (empty), `tests/reach/test_tools.py`, `tests/reach/test_reach.py`.
- Modify: `src/aicad/checks.py` (`Shift`, `Moved` after `Spin` :233-243; `Reach` after `ScrewFits` :317-328; the module docstring's declarations paragraph), `src/aicad/kernel/measure.py` (`_motion_trsf` :1353-1373: a `Shift`; `_run_one` :257-266: `Reach`'s dispatch; the imports :80), `src/aicad/__init__.py` (`_LAZY` and `__all__`: `reach`, `ball_key`, `hex_key`, `screwdriver`, `thumb_screw`, `Shift`, `Moved`), `src/aicad/diagnostics.py` (`STOPPING`: `tool-blocked`), main spec §4.2 (its line), `tests/test_meta.py:72-74` (`PURE` gains `"aicad.reach"`: the new pure module).

**Interfaces:**
- *Consumes:* Task 1's `key_for`, `PH1`, `PH2`, `HAND_D`, `HAND_L`, `FINGERS`, `HexKey`, `Screwdriver`; `aicad.hole.checks.bearing_depth`; `kernel.hole_checks._holder`, `_world`, `hole_axes`; `kernel.evaluate.port_frame`; `kernel.measure._result`, `_bounding`, `_faces_text`, `_local_text`, `_step_moves`; `kernel.faces.extent_along`, `volume_props`.
- *Produces:*
  - `aicad.checks.Shift(vector=(0.0, 0.0, 0.0))`: a unit moved `vector` mm in the checking assembly's own axes; `_motion_trsf` reads it (P·T·P⁻¹).
  - `aicad.checks.Moved(label, moves)`: parts at another position, `moves` `((unit, Shift or Spin), ...)`.
  - `aicad.checks.Reach(targets, tool, room, at)` (a `Declaration`): `default_name` `reach(<targets>)` and ` at <label>` when moved.
  - `aicad.reach`: `Piece(start, length, d, what)`; `KeyTool(key=None, room=None, tilt=0.0)`, `DriverTool(driver=None, room=None)`, `FingerTool(knob_d)`; `hex_key(size=None, room=None)`, `ball_key(angle=25*deg, size=None, room=None)`, `screwdriver(tip=None, room=None)`, `thumb_screw(knob_d)`, `tool_for(screw)`, `envelope(tool, screw, room=None) -> tuple[Piece, ...]`, `tool_text(tool, screw, room=None) -> str`, `head_top(spec, screw) -> float`, `TILT_STEPS = 12`, `reach(holes, tool=None, room=None, *, at=None, name=None) -> Reach`.
  - `aicad.kernel.reach.measure_reach(node, decl, profile) -> CheckResult`; code `tool-blocked` on a failure.

- [ ] **Step 1: Write the failing tests.** `tests/reach/test_tools.py`:

```python
"""The reach check's tools (D1 Task 6, spec §3): DIN 911 keys by the screw, a straight shaft Ø(e + 1mm) for room
(default the long arm), a Ø20 hand zone beyond; PH1/PH2 by size; a thumb screw's finger zone; the refusals."""
import pytest

from aicad import M3, M3_HEATSET, M4, UNC6_32, WOOD_8, Box, Holes, Part, deg, hole, mm, reach
from aicad.core.graph import ModelError
from aicad.reach import (FingerTool, KeyTool, Piece, ball_key, envelope, hex_key, screwdriver, thumb_screw, tool_for,
                         tool_text)


def test_an_m3_socket_head_takes_the_2_5mm_key():
    """Spec §3: M3 -> 2.5mm key (DIN 911), a Ø(2.82 + 1) shaft for its 56mm long arm, then a Ø20 hand zone."""
    assert envelope(tool_for(M3), M3) == (Piece(0.0, 56.0, 3.82, "key"), Piece(56.0, 20.0, 20.0, "hand"))
    assert envelope(hex_key(room=18 * mm), M3) == (Piece(0.0, 18.0, 3.82, "key"), Piece(18.0, 20.0, 20.0, "hand"))
    assert envelope(tool_for(M4), M4)[0] == Piece(0.0, 63.0, 4.39, "key")
    assert envelope(tool_for(M3), M3, room=30 * mm)[0].length == 30.0
    assert tool_text(tool_for(M3), M3) == "a 2.5mm hex key (DIN 911), 56mm into the socket, a hand beyond"


def test_phillips_heads_take_a_screwdriver_by_size():
    assert envelope(tool_for(UNC6_32), UNC6_32) == (Piece(0.0, 60.0, 4.0, "shaft"), Piece(60.0, 20.0, 18.0, "handle"))
    assert envelope(tool_for(WOOD_8), WOOD_8) == (Piece(0.0, 100.0, 6.0, "shaft"), Piece(100.0, 20.0, 36.0, "handle"))
    assert envelope(screwdriver("PH1"), M3)[0].d == 4.0


def test_a_thumb_screw_and_a_ball_key():
    assert envelope(thumb_screw(16 * mm), M4) == (Piece(0.0, 20.0, 36.0, "fingers"),)
    key = ball_key(angle=25 * deg)
    assert isinstance(key, KeyTool) and key.tilt == 25.0 and isinstance(thumb_screw(16 * mm), FingerTool)


class Base(Part):
    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 8 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.slab.top)


@pytest.mark.parametrize("call, words", [
    (lambda: reach(Base().record().inserts), "reach takes a hole.clearance Holes"),
    (lambda: reach(Holes(hole.clearance(M3)), tool="2.5mm key"), "tool= is hex_key(), ball_key()"),
    (lambda: reach(Holes(hole.clearance(M3)), room=0 * mm), "room must be positive"),
    (lambda: ball_key(angle=60 * deg), "a ball end tilts at most 30deg"),
])
def test_the_refusals_are_bad_check_args(call, words):
    with pytest.raises(ModelError) as exc:
        call()
    assert exc.value.code == "bad-check-args" and words in exc.value.message, exc.value.message
```

`tests/reach/test_reach.py`:

```python
"""reach measured (D1 Task 6, spec §3): the envelope against every other part, the failure naming the screw, the
part in the way, where and the fix (an access hole, the key's short arm, a longer key, a ball-end key), at another
position (`at=`), and a port's screw."""
import pytest

from aicad import M3, Assembly, Box, Holes, Moved, Part, Shift, ball_key, build, hole, mm, reach
from aicad.parts import Coupler


class Plate(Part):
    """A 40mm plate, z 0..8, an M3 counterbored from its top at the centre: the head's top 7.8mm up."""

    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 8 * mm)
        self.screws = Holes(hole.clearance(M3, seat="counterbore")).through(self.slab.top)


class Block(Part):
    """A box `size` (x, y, z) standing on z = 0 at its centre (placed by the assembly)."""

    size = (30, 30, 5)

    def build(self):
        self.box = Box(*(s * mm for s in self.size))


def scene(z, size=(30, 30, 5), x=0, tool=None, at=None, room=None):
    """The plate and a block at (x, 0, z); one reach of the plate's screw."""
    block = type("B", (Block,), {"size": size})

    class Scene(Assembly):
        def build(self):
            self.plate = Plate()
            self.lid = block().at(x * mm, 0 * mm, z * mm)

        def checks(self):
            moved = None if at is None else Moved("lid away", ((self.lid, Shift((0.0, 0.0, at))),))
            yield reach(self.plate.screws, tool=tool, room=room, at=moved)

    [check] = build(Scene()).checks
    return check


def test_a_part_over_the_head_blocks_the_key_and_names_an_access_hole():
    check = scene(30)
    assert check.status == "fail" and check.code == "tool-blocked", check.message
    for words in ("plate.screws", "lid", "the key (3.82mm across, 0 to 56mm out from the head)",
                  "an access hole ≥ Ø4mm through lid"):
        assert words in check.message, (words, check.message)
    assert "bounded by lid.box." in check.message  # the face in the way (L1 Task 6 style: point and faces)


def test_a_part_over_the_hand_names_the_short_arm():
    check = scene(70)
    assert check.status == "fail" and "the hand" in check.message and "room=18*mm" in check.message, check.message


def test_a_post_beside_the_screw_names_a_longer_key():
    check = scene(8, size=(4, 4, 62), x=8)  # a post from z 8 to 70, 6 to 10mm off the axis: in the hand zone
    assert check.status == "fail" and "a longer key: room ≥ 63mm" in check.message, check.message


def test_clear_above_the_hand_passes():
    check = scene(100)
    assert check.status == "pass" and "1 screw reachable" in check.message, check.message


def test_a_ball_end_key_tilts_past_a_narrow_block():
    narrow = dict(size=(6, 6, 5), z=30)
    straight = scene(**narrow)
    assert straight.status == "fail" and "tool=ball_key()" in straight.message, straight.message
    tilted = scene(**narrow, tool=ball_key())
    assert tilted.status == "pass" and "tilted 25deg" in tilted.message, tilted.message


def test_at_another_position_the_block_is_out_of_the_way():
    assert scene(30, at=100.0).status == "pass"
    assert "at lid away" in scene(30, at=100.0).name


def test_a_ports_screw_is_reached_along_its_frame():
    class Shaft(Assembly):
        def build(self):
            self.coupler = Coupler()
            self.wall = type("W", (Block,), {"size": (5, 30, 30)})().at(25 * mm, 0 * mm, 0 * mm)

        def checks(self):
            yield reach([self.coupler.set_a, self.coupler.set_b])

    [check] = build(Shaft()).checks
    assert check.status == "fail" and "coupler.set_a" in check.message and "wall" in check.message, check.message
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/reach -q` gives `ImportError: cannot import name 'reach' from 'aicad'`.

- [ ] **Step 3: The declarations.** In `aicad/checks.py`, after `Spin`:

```python
@dataclass(frozen=True)
class Shift:
    """A straight-line motion (D1): a unit moved `vector` (mm) in the checking assembly's own axes, wherever it was
    placed: a carriage along its rods (`mech.Slide`), a part moved out of a tool's way (`reach(..., at=)`)."""

    vector: tuple = (0.0, 0.0, 0.0)


@dataclass(frozen=True, eq=False)
class Moved:
    """Parts at another position (D1, `reach(..., at=)`): `moves` `((unit, motion), ...)`, each motion a `Shift` or
    a `Spin`, as a sweep's step's; `label` says where (`"carriage at 70mm"`). `mech.Slide.to(position)` makes one."""

    label: str
    moves: tuple
```

  and after `ScrewFits`:

```python
@dataclass(frozen=True, eq=False)
class Reach(Declaration):
    """`reach(...)`'s declaration (D1 spec §3, `aicad.reach`): `targets` the holes (a `hole.clearance` Holes of a
    direct child) and ports (a direct child's frame port carrying a screw as its hardware) whose screws are driven;
    `tool` (None: by each screw); `room` (mm, or None: the tool's own); `at` a `Moved`, or None as placed. Measured
    on the placed assembly (`kernel.reach`)."""

    targets: tuple = ()
    tool: object = None
    room: float | None = None
    at: object = None

    def default_name(self) -> str:
        names = ", ".join(_feature_name(t) if not isinstance(t, Port) else f"{short_name(t.owner)}.{t.name}"
                          for t in self.targets)
        return f"reach({names})" + (f" at {self.at.label}" if self.at is not None else "")
```

  In `kernel/measure.py`'s `_motion_trsf`, first:

```python
    if isinstance(motion, Shift):  # D1: a straight line in the checking assembly's own axes
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(*motion.vector))
        return move if node.placement is None else node.placement.Multiplied(move).Multiplied(
            node.placement.Inverted())
```

  and in `_run_one`, before `RigidSweep`: `if isinstance(decl, Reach): from aicad.kernel.reach import measure_reach; return measure_reach(node, decl, profile)`.

- [ ] **Step 4: The tools.** `src/aicad/reach.py`:

```python
"""Tool reach (D1 spec §3): `reach(holes, tool=None, room=None, *, at=None)`, an assembly check that each screw can
be driven once the parts are together. Each screw's tool envelope runs along its axis outward from the head's top:
a hex key's shaft Ø(across corners + 1mm) for `room` (default the key's long arm, DIN 911's l1: the long arm in the
socket, conservatively), then a Ø20 x 20mm hand zone; a screwdriver's shaft for its blade, then its handle; a thumb
screw's Ø(knob + 20mm) finger zone. The kernel cuts each against every other part (`kernel.reach`). The keys are
DIN 911's (Böllhoff); the screwdrivers, the hand and the fingers are typical, so the check is conservative: a false
"blocked" costs a redesign, a false "reachable" a stripped build. `ball_key(angle=25*deg)` lets the key tilt that
far (a ball-end key, Wera's 25deg).

    yield reach(self.plate.motor_screws)                         # a 2.5mm key's room for each M3
    yield reach(self.carriage.nut_screws, tool=ball_key())       # tilting up to 25deg
    yield reach(self.plate.motor_screws, at=slide.to(0 * mm))    # with the carriage lowered (mech.Slide)
    yield reach([self.coupler.set_a, self.coupler.set_b])        # a port's screw, along its frame

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.catalog import UNC6_32, Bolt, WoodScrew
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, deg, require, value_text
from aicad.errors import caller_source

TILT_STEPS = 12  # azimuths a ball-end key's tilts are tried at (and the default tool's, to name one in a fix)
PH1_UP_TO = 3.6  # mm: a Phillips screw up to this diameter (#6, M3.5) takes a PH1, a larger one a PH2 (typical)
MAX_TILT = 30.0  # deg: no ball end is sold that turns further (Wera and Bondhus give 25deg)


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


@dataclass(frozen=True)
class Piece:
    """One cylinder of an envelope, along the screw's axis outward from the head's top: `start` to `start + length`
    (mm), `d` across; `what` names it (`"key"`, `"hand"`, `"shaft"`, `"handle"`, `"fingers"`)."""

    start: float
    length: float
    d: float
    what: str


@dataclass(frozen=True)
class KeyTool:
    """A hex key: `key` a DIN 911 `HexKey` (None: the screw's own), `room` its shaft's length (mm; None: its long
    arm), `tilt` how far a ball end may turn off the axis (deg)."""

    key: object = None
    room: float | None = None
    tilt: float = 0.0


@dataclass(frozen=True)
class DriverTool:
    """A screwdriver: `driver` a `Screwdriver` (None: PH1 or PH2 by the screw's size), `room` its shaft's length."""

    driver: object = None
    room: float | None = None


@dataclass(frozen=True)
class FingerTool:
    """A thumb screw turned by hand: `knob_d` its knob (mm); the fingers take Ø(knob + 20mm), 20mm out."""

    knob_d: float


TOOLS = (KeyTool, DriverTool, FingerTool)


def _room(room, source) -> float | None:
    if room is None:
        return None
    value = require(room, "length", "reach room", source).value
    if not value > 0:
        raise _bad(f"reach room must be positive, got {room}", source)
    return value


def hex_key(size=None, room=None) -> KeyTool:
    """A DIN 911 key of `size` (mm across flats, a number; None: the screw's own), its shaft `room` long."""
    from aicad.parts.data import hex_key as key

    source = caller_source()
    return KeyTool(None if size is None else key(size), _room(room, source))


def ball_key(angle=25 * deg, size=None, room=None) -> KeyTool:
    """A ball-end hex key, tilting up to `angle` off the screw's axis (Wera's 25deg)."""
    from aicad.parts.data import hex_key as key

    source = caller_source()
    tilt = require(angle, "angle", "ball_key angle", source).value
    if not 0 < tilt <= MAX_TILT:
        raise _bad(f"ball_key angle: a ball end tilts at most {MAX_TILT:g}deg (Wera's is 25deg), got {angle}", source)
    return KeyTool(None if size is None else key(size), _room(room, source), tilt)


def screwdriver(tip=None, room=None) -> DriverTool:
    """A Phillips screwdriver, `tip` "PH1" or "PH2" (None: by the screw's size), its shaft `room` long."""
    from aicad.parts.data import screwdriver as driver

    source = caller_source()
    return DriverTool(None if tip is None else driver(tip), _room(room, source))


def thumb_screw(knob_d) -> FingerTool:
    """A thumb screw's knob of `knob_d` across: the fingers round it take Ø(knob + 20mm) (typical)."""
    source = caller_source()
    knob = require(knob_d, "length", "thumb_screw knob_d", source).value
    if not knob > 0:
        raise _bad(f"thumb_screw knob_d must be positive, got {knob_d}", source)
    return FingerTool(knob)


def tool_for(screw) -> KeyTool | DriverTool:
    """The tool a screw takes: a `Bolt` (a socket head, or ISO 10642's hex-socket flat head) a hex key; a Phillips
    head (a wood screw, the oval-headed `UNC6_32`) a screwdriver."""
    if isinstance(screw, Bolt) and screw is not UNC6_32:
        return KeyTool()
    return DriverTool()


def envelope(tool, screw, room=None) -> tuple[Piece, ...]:
    """`tool`'s envelope for `screw`, from the head's top outward; `room` (mm or a length) overrides the tool's."""
    from aicad.parts.data import FINGERS, HAND_D, HAND_L, PH1, PH2, key_for

    r = room.value if isinstance(room, Quantity) else room
    hand_l = HAND_L.value
    if isinstance(tool, KeyTool):
        key = tool.key if tool.key is not None else key_for(screw)
        shaft = r if r is not None else tool.room if tool.room is not None else key.l1.value
        return (Piece(0.0, shaft, round(key.e.value + 1.0, 6), "key"), Piece(shaft, hand_l, HAND_D.value, "hand"))
    if isinstance(tool, DriverTool):
        driver = tool.driver if tool.driver is not None else PH1 if screw.d.value <= PH1_UP_TO + 1e-9 else PH2
        shaft = r if r is not None else tool.room if tool.room is not None else driver.blade.value
        return (Piece(0.0, shaft, driver.shaft_d.value, "shaft"),
                Piece(shaft, hand_l, driver.handle_d.value, "handle"))
    return (Piece(0.0, hand_l, tool.knob_d + FINGERS.value, "fingers"),)


def tool_text(tool, screw, room=None) -> str:
    """The tool in words, as a reach message names it."""
    from aicad.parts.data import key_for

    pieces = envelope(tool, screw, room)
    if isinstance(tool, KeyTool):
        key = tool.key if tool.key is not None else key_for(screw)
        kind = "ball-end hex key" if tool.tilt else "hex key"
        tilt = f", tilting up to {tool.tilt:g}deg" if tool.tilt else ""
        return f"a {key.s.value:g}mm {kind} (DIN 911), {pieces[0].length:g}mm into the socket{tilt}, a hand beyond"
    if isinstance(tool, DriverTool):
        return f"a screwdriver, {pieces[0].d:g}mm shaft {pieces[0].length:g}mm long, a {pieces[1].d:g}mm handle"
    return f"fingers round a {tool.knob_d:g}mm knob"


def head_top(spec, screw) -> float:
    """How far (mm) the head's top stands out from a clearance hole's mouth along its axis (negative: below the
    surface): a socket head bears on its counterbore's floor (or the surface), a flat head sits in its countersink,
    `recess` below (or on the surface); a port's screw (`spec` None) has its head's top at the port's origin."""
    if spec is None:
        return 0.0
    from aicad.hole.checks import bearing_depth

    bear = bearing_depth(spec, screw)
    return -bear if screw.head == "flat" else screw.head_h.value - bear


def reach(holes, tool=None, room=None, *, at=None, name: str | None = None):
    """Each screw of `holes` can be driven (D1 spec §3): `holes` a `hole.clearance` Holes of a direct child (each of
    its holes; a part pattern instance's too), a direct child's frame port whose `hardware` is a screw (a coupler's
    `set_a`), or a list of them; `tool` None (by each screw: `tool_for`) or `hex_key()`, `ball_key()`,
    `screwdriver()`, `thumb_screw(knob_d)`; `room` the tool shaft's length; `at` a `Moved` (`slide.to(70*mm)`): the
    check at that position. A failure (`tool-blocked`) names the screw, the part in the way, where (its point and
    faces) and the fix: an access hole through it, the key's short arm, a longer key, or a ball-end key."""
    from aicad.checks import Moved, Reach
    from aicad.core.features import Holes
    from aicad.core.part import Port

    source = caller_source()
    targets = list(holes) if isinstance(holes, (list, tuple)) else [holes]
    if not targets:
        raise _bad("reach takes a hole.clearance Holes, or a port whose hardware is a screw, or a list of them; got "
                   "an empty list", source)
    for t in targets:
        ok_holes = isinstance(t, Holes) and t.spec is not None and t.spec.purpose == "clearance"
        ok_port = isinstance(t, Port) and t.kind in ("frame", "datum") and isinstance(t.hardware, (Bolt, WoodScrew))
        if not (ok_holes or ok_port):
            raise _bad(f"reach takes a hole.clearance Holes of a direct child (each hole's screw), or a frame port "
                       f"whose hardware is a screw (a coupler's set_a), got {value_text(t)}", source)
    if tool is not None and not isinstance(tool, TOOLS):
        raise _bad(f"reach tool= is hex_key(), ball_key(), screwdriver() or thumb_screw(knob_d), or None for each "
                   f"screw's own, got {value_text(tool)}", source)
    if at is not None and not isinstance(at, Moved):
        raise _bad(f"reach at= takes a position, slide.to(70*mm) (a Moved), got {value_text(at)}", source)
    return Reach(tuple(targets), tool, _room(room, source), at, name=name, source=source)
```

- [ ] **Step 5: The measuring.** `src/aicad/kernel/reach.py`:

```python
"""`reach` measured (D1 spec §3): each screw's tool envelope (`aicad.reach.envelope`), cylinders along its axis
outward from the head's top, cut (`BRepAlgoAPI_Common`) against every other direct child of the checking assembly
but `Tool`s, boxes first. A part `at=` moves is tested where it went (the envelope moved back into its frame, so
its faces keep their names). A blocked screw's fix is searched: a ball-end key's tilts, the key's short arm, a
longer key, else an access hole through the part in the way."""
import math
from dataclasses import dataclass

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.Bnd import Bnd_Box
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf

from aicad.checks import FAIL, PASS
from aicad.core.part import Port
from aicad.core.units import Quantity
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import extent_along, volume_props
from aicad.kernel.hole_checks import _holder, _world, hole_axes
from aicad.kernel.measure import _bounding, _faces_text, _local_text, _result, _step_moves
from aicad.reach import TILT_STEPS, KeyTool, Piece, envelope, head_top, tool_for, tool_text

BLOCK = 1e-3  # mm³: an overlap above this blocks a tool (a boolean's noise is far below)
LONGEST = 150.0  # mm: a longer key is offered up to this room
SHORT_ARM_FIX = "the key's short arm in the socket, reach(..., room={l2:g}*mm), clears it"


@dataclass(frozen=True)
class _Head:
    label: str  # the screw's name: plate.screws[0], coupler.set_a
    point: tuple  # its head's top, world
    out: tuple  # its axis outward, a world unit vector
    screw: object
    owner: object  # the Built that holds the hole or port


@dataclass(frozen=True)
class _Hit:
    piece: Piece
    unit: object  # the Built in the way
    volume: float
    centre: tuple
    names: list
    marks: tuple


def _cylinder(point, axis, piece: Piece):
    start = tuple(p + piece.start * a for p, a in zip(point, axis))
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start), gp_Dir(*axis)), piece.d / 2, piece.length).Shape()


def _box(shape) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    return box


def _move(point, trsf):
    if trsf is None:
        return point
    p = gp_Pnt(*point).Transformed(trsf)
    return (p.X(), p.Y(), p.Z())


def _turn(v, trsf):
    if trsf is None:
        return v
    from OCP.gp import gp_Vec

    w = gp_Vec(*v).Transformed(trsf)
    return (w.X(), w.Y(), w.Z())


def _heads(node, decl, moves) -> list[_Head]:
    out = []
    for target in decl.targets:
        if isinstance(target, Port):
            owner = node.children.get(target.owner.name)
            frame = port_frame(node, target)
            t = moves.get(target.owner.name)
            out.append(_Head(f"{target.owner.name}.{target.name}", _move(frame.point(), t), _turn(frame.n, t),
                             target.hardware, owner))
            continue
        owner = _holder(node, target, "reach", decl)
        t = moves.get(owner.part.name)
        screw = target.spec.item
        top = head_top(target.spec, screw)
        for a in hole_axes(owner, target):
            mouth, into, _ = _world(owner, a)
            out_axis = tuple(-c for c in into)
            point = tuple(m + top * o for m, o in zip(mouth, out_axis))
            out.append(_Head(a.name(target), _move(point, t), _turn(out_axis, t), screw, owner))
    return out


def _first_hit(point, axis, pieces, bodies) -> _Hit | None:
    """The first piece, nearest the head first, that a body overlaps by more than `BLOCK`, with where."""
    for piece in pieces:
        tool = _cylinder(point, axis, piece)
        box = _box(tool)
        for unit, shape, ubox, trsf in bodies:
            moved = tool if trsf is None else tool.Moved(TopLoc_Location(trsf.Inverted()))
            if (box if trsf is None else _box(moved)).IsOut(ubox):
                continue
            op = BRepAlgoAPI_Common(moved, shape)
            if not op.IsDone():
                continue
            props = volume_props(op.Shape())
            if props.Mass() > BLOCK:
                c = props.CentreOfMass()
                names, marks = _bounding(op, unit, op.Shape())
                return _Hit(piece, unit, props.Mass(), _move((c.X(), c.Y(), c.Z()), trsf), names, tuple(marks))
    return None


def _tilted(head: _Head, pieces, bodies, angle: float):
    """`(tilt, azimuth vector)` of the first tilt (angle/2, then angle, at `TILT_STEPS` azimuths) that clears every
    piece, else None."""
    a = head.out
    ref = (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = _unit(_cross(a, ref))
    v = _cross(a, u)
    for tilt in (angle / 2, angle):
        s, c = math.sin(math.radians(tilt)), math.cos(math.radians(tilt))
        for k in range(TILT_STEPS):
            phi = 2 * math.pi * k / TILT_STEPS
            side = tuple(math.cos(phi) * x + math.sin(phi) * y for x, y in zip(u, v))
            axis = tuple(c * x + s * y for x, y in zip(a, side))
            if _first_hit(head.point, axis, pieces, bodies) is None:
                return tilt, side
    return None


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def _direction_text(v) -> str:
    i = max(range(3), key=lambda k: abs(v[k]))
    return f"{'+' if v[i] > 0 else '-'}{'xyz'[i]}" if abs(v[i]) > 0.9 else "(" + ", ".join(
        f"{round(c, 2) + 0.0:g}" for c in v) + ")"


def _fix(head: _Head, tool, hit: _Hit, bodies, room) -> str:
    name = hit.unit.part.path.rsplit(".", 1)[-1]
    access = f"an access hole ≥ Ø{math.ceil(hit.piece.d * 2) / 2:g}mm through {name} along the screw's axis"
    pieces = envelope(tool, head.screw, room)
    fixes = []
    if hit.piece.what in ("hand", "handle") and isinstance(tool, KeyTool):
        from aicad.parts.data import key_for

        key = tool.key if tool.key is not None else key_for(head.screw)
        short = envelope(tool, head.screw, key.l2.value)
        if _first_hit(head.point, head.out, short, bodies) is None:
            fixes.append(SHORT_ARM_FIX.format(l2=key.l2.value))
        else:
            _, hi = extent_along(hit.unit.shape, head.point, head.out)
            need = math.ceil(hi + 0.5)
            longer = envelope(tool, head.screw, float(need))
            if need <= LONGEST and _first_hit(head.point, head.out, longer, bodies) is None:
                fixes.append(f"a longer key: room ≥ {need:g}mm takes the hand past {name} (reach(..., "
                             f"room={need:g}*mm))")
    if isinstance(tool, KeyTool) and not tool.tilt:
        tilt = _tilted(head, pieces, bodies, 25.0)
        if tilt is not None:
            fixes.append(f"a ball-end key tilted {tilt[0]:g}deg toward {_direction_text(tilt[1])} clears it "
                         "(tool=ball_key())")
    fixes.append(access)
    return "; or ".join(fixes)


def _bodies(node, moves) -> list:
    """`(unit, shape, box, move)` of every direct child with a body but a `Tool`: its shape as built, its box where
    `at=` moved it (`move`, or None)."""
    out = []
    for unit in node.children.values():
        if unit.part.kind == "tool" or not unit.solids():
            continue
        t = moves.get(unit.part.name)
        out.append((unit, unit.shape, _box(unit.shape if t is None else unit.shape.Moved(TopLoc_Location(t))), t))
    return out


def measure_reach(node, decl, profile):
    """`decl` (a `Reach`) on `node`'s placed children (D1 spec §3)."""
    moves = _step_moves(node, decl, decl.at.moves) if decl.at is not None else {}
    bodies = _bodies(node, moves)
    heads = _heads(node, decl, moves)
    tilted, blocked = [], []
    for head in heads:
        tool = decl.tool if decl.tool is not None else tool_for(head.screw)
        pieces = envelope(tool, head.screw, decl.room)
        hit = _first_hit(head.point, head.out, pieces, bodies)
        if hit is None:
            continue
        if isinstance(tool, KeyTool) and tool.tilt:
            found = _tilted(head, pieces, bodies, tool.tilt)
            if found is not None:
                tilted.append((head, found))
                continue
        blocked.append((head, tool, hit))
    where = "" if decl.at is None else f" at {decl.at.label}"
    if not blocked:
        what = tool_text(decl.tool or tool_for(heads[0].screw), heads[0].screw, decl.room)
        tilts = "".join(f"; {h.label} tilted {t:g}deg toward {_direction_text(s)}" for h, (t, s) in tilted)
        noun = "screw" if len(heads) == 1 else "screws"
        return _result(node, decl, PASS, f"{len(heads)} {noun} reachable{where}: {what}, clear of every part{tilts}",
                       Quantity(0.0, "volume"), Quantity(0.0, "volume"))
    head, tool, hit = blocked[0]
    name = hit.unit.part.path.rsplit(".", 1)[-1]
    p = hit.piece
    more = f" ({len(blocked) - 1} more blocked)" if len(blocked) > 1 else ""
    message = (f"{head.label}'s {head.screw} is blocked{where} by {name}: {tool_text(tool, head.screw, decl.room)}; "
               f"the {p.what} ({p.d:g}mm across, {p.start:g} to {p.start + p.length:g}mm out from the head) overlaps "
               f"{name} by {round(hit.volume, 3):g}mm³ at {_local_text(node, hit.centre)}, bounded by "
               f"{_faces_text(hit.names)}{more}; fix: {_fix(head, tool, hit, bodies, decl.room)}")
    return _result(node, decl, FAIL, message, Quantity(hit.volume, "volume"), Quantity(0.0, "volume"),
                   code="tool-blocked", location=hit.centre, marks=hit.marks)
```

  The message's faces come from `_bounding` exactly as `no_interference`'s do (L1 Task 6's format). A blocker that `at=` moved is cut in its own place: the envelope is moved back by the inverse of its move (`_first_hit`), so its faces keep their names, and the overlap's centre is moved forward again.

- [ ] **Step 6: Exports and the code.** `aicad/__init__.py`: `**dict.fromkeys(("reach", "ball_key", "hex_key", "screwdriver", "thumb_screw"), "aicad.reach")`, `"Shift"` and `"Moved"` under `"aicad.checks"`, all seven in `__all__`. `diagnostics.py` `STOPPING`, after `"gear-mesh-gap", "gear-interference",`: `# a reach check's failure: a tool's envelope blocked by a part (D1, aicad.reach)` and `"tool-blocked",`. Main spec §4.2: "- `tool-blocked` (error): a `reach` check whose tool envelope (a DIN 911 key's shaft and hand zone, a screwdriver, fingers) overlaps another part, naming the screw, the part, where, and the fix: an access hole, the key's short arm, a longer key, or a ball-end key (*D1*)". `tests/test_meta.py` `PURE` gains `"aicad.reach"` (reason: the new pure module).

- [ ] **Step 7: Run the tests:** `uv run pytest tests/reach tests/test_meta.py tests/test_codes.py tests/test_errors.py tests/mech/test_turns.py -q`. Expected: all pass (`_motion_trsf`'s other motions unchanged).

- [ ] **Step 8: Commit:**

```bash
git add src/aicad/reach.py src/aicad/kernel/reach.py src/aicad/checks.py src/aicad/kernel/measure.py src/aicad/__init__.py \
  src/aicad/diagnostics.py tests/reach tests/test_meta.py docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "D1 Task 6: reach(): DIN 911 keys, screwdrivers and fingers swept from each screw's head against every part, tool-blocked naming the part, where and the fix; Shift and Moved

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Slides and lead screws over their stroke, `Rack.for_stroke`, the load path

**Files:**
- Create: `src/aicad/kits/mech/slide.py`, `tests/mech/test_slide.py`, `tests/mech/test_lead_screw.py`, `tests/reach/test_probe.py`.
- Modify: `src/aicad/kits/mech/train.py` (`pair_relation` :31-46, `_pair_name` :79-80, `Train.__init__` :108-186, `_reach` :188-192, `kind` :203-205, `driver` new, `poses` :266-303, `_position` :259-264), `src/aicad/kits/mech/checks.py` (`_spin` :206-208, `_label` :211-215, `_train_turns` :285-314, `turns` :317-348, `_slide_turns`, `_stroke`), `src/aicad/kits/mech/parts.py` (`Rack.for_stroke` after `_fit` :495-509), `src/aicad/kits/mech/help.py` (`gears_text`: slides and lead screws), `src/aicad/kits/mech/__init__.py` (exports `Slide`, `LeadScrewPair`), `src/aicad/checks.py` (`RigidSweep` :246-284: `between`, `ts`, `stroke`), `src/aicad/kernel/measure.py` (`sweep_samples` :1403-1482: the continuous refinement; `_rigid_sweep` :1505-1561: `code=decl.code or None`), `src/aicad/lints.py` (`load-path`), `src/aicad/kernel/lint.py` (`IMPLEMENTED` :1204-1208, the tree lints :104-107, `_nut_flange_loads`), `src/aicad/diagnostics.py` (`ALLOWABLE`: `load-path`), main spec §4.2.

**Interfaces:**
- *Consumes:* Task 1's `LeadScrewSpec`, `FlangeNutSpec`; Task 2's `LeadScrew`, `FlangeNut`, `LinearBearing`, `Rod`; Task 6's `Shift`, `Moved`, `reach`; `RigidSweep`, `Spin`, `_step_moves`, `_unit`, `_midpoint`, `Sample`; `port_frame`.
- *Produces:*
  - `mech.Slide(part, along, range, *, at=None, carried=(), rides=())`: `.part`, `.vector`, `.lo`, `.hi`, `.at` (mm floats), `.carried`, `.rides` (patterns expanded), `.moving`, `.stroke` (a length), `.shift(position_mm) -> Shift`, `.to(position) -> Moved`.
  - `mech.LeadScrewPair(screw, nut=None)`: `.screw` (`LeadScrewSpec`), `.nut`, `.lead`, `.hand`, `.travel(angle) -> Quantity` (−h·lead·angle/360deg).
  - `pair_relation(LeadScrewPair) -> ("lift", -h·lead/2π mm per rad, 360.0, None)`; `Train(links, same_shaft=(), carried=(), rides=())` (a lift link's b a part, or a `Slide`), `.rides`, `.driver(member)`, `.kind(member)` `"lift"`.
  - `turns(first, second, mesh=None, *, ..., steps=None, over=None, also=None, name=None)`: a `Slide` second sweeps its stroke (default its whole range); a train with a lift link sweeps `over=` (a length: the lift member's change); both continuous, 10 steps by default (gears keep 5).
  - `RigidSweep(..., between=None, ts=(), stroke=0.0)`; `REFINE = 0.1` (kernel).
  - `Rack.for_stroke(spec, stroke, pinion, margin=None) -> Quantity`.
  - lint `load-path` (info, origin `kits.mech`).

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_lead_screw.py`:

```python
"""Lead screws and slides proved over their stroke (D1 Task 7, spec §4, §9.2): a lead-screw slide passes turns
over its stroke and fails when the stroke is too long, naming the position; a collision between two samples is still
found (the continuous refinement); the load-path note; LeadScrewPair's relation and refusals; Rack.for_stroke."""
import math

import pytest

from aicad import Assembly, Box, Datum, Holes, Part, Pose, build, deg, hole, joint, mm, xyz
from aicad.kits import mech
from aicad.parts import LM8UU, FlangeNut, LeadScrew, LinearBearing, Rod, lead_screw
from aicad.parts.data import FlangeNutSpec

ROD_X = 25 * mm


class Base(Part):
    """The stand's base, z 0..8, the rods' slide bores through it; the top plate is another, at z 120."""

    process = "fdm"

    def build(self):
        self.slab = Box(80 * mm, 30 * mm, 8 * mm)
        self.seats = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(x=-ROD_X, y=0 * mm), xyz(x=ROD_X, y=0 * mm)]).through(
            self.slab.top)


class Carriage(Part):
    """A 70 x 24 x 24mm block on two LM8UU, the T8 nut's body up through it; `nut` its underside (the flange under
    the carriage, so its weight bears on it), `nut_top` its top (the flange on top: the carriage hangs)."""

    process = "fdm"

    def build(self):
        self.block = Box(70 * mm, 24 * mm, 24 * mm)
        self.pockets = Holes(hole.bore(LM8UU, fit="press"), at=[xyz(x=-ROD_X, y=0 * mm), xyz(x=ROD_X, y=0 * mm)]).through(
            self.block.top)
        self.nut_bore = Holes(hole.bore(10 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.block.top)
        self.under = Datum.frame(normal="-z")
        self.over = Datum.frame(at=(0 * mm, 0 * mm, 24 * mm), normal="+z")
        self.port("nut", self.under)
        self.port("nut_top", self.over)


class Tab(Part):
    """A 6 x 6 x 2mm tab at z 46..48, in the carriage's way between the 0 and 30mm samples."""

    def build(self):
        self.box = Box(6 * mm, 6 * mm, 2 * mm)


class Stand(Assembly):
    """A lead-screw stage: base, top plate at z 120, two rods, a Tr8x2 screw (z 12..112), the carriage on four
    LM8UU (two per rod: one here), its T8 nut under it; the carriage built at z 20."""

    flip = False
    tab = False

    def build(self):
        self.base = Base()
        self.top = Base().at(0 * mm, 0 * mm, 120 * mm)
        self.rods = Rod(8 * mm, length=124 * mm).at_each([Pose(sx * ROD_X, 0 * mm, 2 * mm) for sx in (-1, 1)])
        self.screw = LeadScrew("Tr8x2", 100 * mm).at(0 * mm, 0 * mm, 12 * mm)
        self.carriage = Carriage().at(0 * mm, 0 * mm, 20 * mm)
        self.bearings = LinearBearing("LM8UU").at_each([Pose(sx * ROD_X, 0 * mm, 20 * mm) for sx in (-1, 1)])
        self.nut = FlangeNut("T8")
        joint(self.carriage.nut_top if self.flip else self.carriage.nut, self.nut.flange)
        if self.tab:
            self.stop = Tab().at(30 * mm, -8 * mm, 46 * mm)

    def train(self):
        lead = mech.LeadScrewPair(self.screw, self.nut)
        return mech.Train([(lead, self.screw, self.nut)], carried=[(self.carriage, self.nut), (self.bearings, self.nut)],
                          rides=[self.rods])

    over = 60 * mm
    steps = None

    def checks(self):
        yield mech.turns(self, self.train(), over=self.over, steps=self.steps)


def stroke(**attrs):
    [check] = build(type("S", (Stand,), attrs)()).checks
    return check


def test_a_lead_screw_slide_passes_over_its_stroke():
    """Spec §9.2: a lead-screw slide passes turns over its stroke."""
    check = stroke()
    assert check.status == "pass", check.message
    assert "11 steps" in check.message and "(nut +60mm)" in check.message, check.message


def test_a_stroke_too_long_fails_naming_the_position():
    """Spec §9.2: ... and fails when its stroke is too long: the carriage meets the top plate at 76mm."""
    check = stroke(over=100 * mm)
    assert check.status == "fail" and check.code is None, check.message
    assert "carriage" in check.message and "top" in check.message and "(nut +" in check.message, check.message


def test_a_collision_between_two_samples_is_found():
    """Spec §4: a collision anywhere along the stroke fails: the tab lies between the 0 and 30mm samples."""
    check = stroke(tab=True, steps=2)
    assert check.status == "fail" and "stop" in check.message, check.message


def test_the_screw_turns_minus_lead_per_turn():
    lead = mech.LeadScrewPair(LeadScrew("Tr8x2", 100 * mm), FlangeNut("T8"))
    assert lead.lead == 2 * mm and lead.travel(360 * deg) == -2 * mm
    assert mech.LeadScrewPair(lead_screw("Tr8x8(P2)")).travel(-90 * deg) == 2 * mm


def test_lead_screw_refusals():
    from aicad.kits.mech import GearError

    with pytest.raises(GearError) as exc:
        mech.LeadScrewPair(Rod(8 * mm, 100 * mm))
    assert "a LeadScrew part or a lead screw spec" in exc.value.message
    ten = FlangeNutSpec("T10", *(v * mm for v in (10, 22, 3.5, 15, 10, 3.5, 16)))
    with pytest.raises(GearError) as exc:
        mech.LeadScrewPair(lead_screw("Tr8x2"), ten)
    assert "for a 10mm screw" in exc.value.message


def test_the_flange_on_top_raises_the_load_path_note():
    hanging = build(type("H", (Stand,), {"flip": True, "checks": lambda self: iter(())})())
    notes = [d for d in hanging.diagnostics if d.code == "load-path"]
    assert len(notes) == 1 and notes[0].level == "info", [(d.code, d.message) for d in hanging.diagnostics]
    assert "put the flange under the carriage so the load bears on it" in notes[0].message
    standing = build(type("U", (Stand,), {"checks": lambda self: iter(())})())
    assert not [d for d in standing.diagnostics if d.code == "load-path"]


def test_rack_for_stroke_keeps_the_pinion_engaged():
    pinion = mech.GearSpec(24, 1.5 * mm)
    p = math.pi * 1.5
    length = mech.Rack.for_stroke(mech.RackSpec.of(pinion), 100 * mm, pinion)
    assert length.value == pytest.approx(math.ceil((100 + 39 + 2 * p) / p) * p)
    assert mech.Rack.for_stroke(pinion, 100 * mm, pinion, margin=0 * mm).value == pytest.approx(
        math.ceil(139 / p) * p)
```

`tests/mech/test_slide.py`:

```python
"""mech.Slide (D1 Task 7, spec §4): a carriage swept over its range by turns(self, slide), carried parts with it,
rides left out; Slide.to for reach; the refusals."""
import pytest

from aicad import M3, Assembly, Box, Holes, Part, Pose, build, hole, mm, reach
from aicad.checks import Moved, Shift
from aicad.kits import mech
from tests.mech.test_lead_screw import Base, Carriage, Stand


class Glide(Stand):
    def checks(self):
        yield mech.turns(self, self.slide())

    def slide(self, hi=60 * mm):
        return mech.Slide(self.carriage, along="+z", range=(0 * mm, hi), carried=[self.bearings, self.nut],
                          rides=[self.rods, self.screw])


def test_a_slide_over_its_range_passes_and_too_far_fails():
    [ok] = build(Glide()).checks
    assert ok.status == "pass" and "carriage at 0mm to carriage at 60mm" in ok.message, ok.message
    far = type("F", (Glide,), {"checks": lambda self: iter([mech.turns(self, self.slide(100 * mm))])})
    [bad] = build(far()).checks
    assert bad.status == "fail" and "carriage at" in bad.message and "top" in bad.message, bad.message


def test_slide_to_is_a_moved_shift():
    s = Glide().record()
    moved = s.slide().to(30 * mm)
    assert isinstance(moved, Moved) and moved.label == "carriage at 30mm"
    assert all(m == Shift((0.0, 0.0, 30.0)) for _, m in moved.moves)
    assert s.carriage in [u for u, _ in moved.moves] and s.bearings[0] in [u for u, _ in moved.moves]


def test_a_slide_driven_by_a_lead_screw():
    """Spec §4: a Slide is a lead-screw link's b: the screw drives the carriage along the slide."""
    class Driven(Glide):
        def checks(self):
            lead = mech.LeadScrewPair(self.screw, self.nut)
            yield mech.turns(self, mech.Train([(lead, self.screw, self.slide())]), over=60 * mm)

    [check] = build(Driven()).checks
    assert check.status == "pass" and "(carriage +60mm)" in check.message, check.message


@pytest.mark.parametrize("kwargs, words", [
    (dict(along="up"), "along is '+x'"),
    (dict(range=(10 * mm, 0 * mm)), "range is (low, high)"),
    (dict(at=80 * mm), "at 80mm lies outside"),
])
def test_slide_refusals(kwargs, words):
    from aicad.kits.mech import GearError

    s = Glide().record()
    args = dict(along="+z", range=(0 * mm, 60 * mm)) | kwargs
    with pytest.raises(GearError) as exc:
        mech.Slide(s.carriage, **args)
    assert words in exc.value.message, exc.value.message
```

`tests/reach/test_probe.py` (spec §9.2's reach criterion on the D1 probe's own model, Decision 22):

```python
"""reach on the D1 probe's stage (D1 Task 7, spec §9.2): its motor plate's four motor screws, drilled as a front and
a back pair; the front pair reachable with the carriage lowered and blocked by the carriage raised; the back pair
blocked by the frame's spine at any travel (6.5mm behind them: a Ø20 hand zone does not fit; conservative)."""
import json
import shutil
from pathlib import Path

import pytest

from aicad.cli import main

PROBE = Path(__file__).parents[2] / "docs" / "superpowers" / "practice" / "d1-probe" / "project"
STAGE = '''"""The D1 probe's stage, its motor screws drilled as a front and a back pair, swept by reach."""
from aicad import M3, Assembly, Box, Holes, Length, Pose, hole, mm, reach, xyz
from aicad.kits import mech
from parts.bought import Coupler, LeadScrew, Motor, Rod
from parts.carriage import Carriage
from parts.dims import (COUPLER_BOTTOM, FRAME_W, MOTOR, PLATE_BOTTOM, PLATE_T, PLATE_TOP, ROD_BOTTOM, ROD_D, ROD_L,
                        ROD_X, SCREW_BOTTOM, SPINE_T, SPINE_Y0)
from parts.frame import Frame
from parts.motor_plate import MotorPlate

LOWEST, STROKE = 22 * mm, 70 * mm


class SplitPlate(MotorPlate):
    def build(self):
        y0, y1 = -22 * mm, SPINE_Y0 + SPINE_T
        self.plate = Box(FRAME_W, y1 - y0, PLATE_T).at(0 * mm, (y0 + y1) / 2, 0 * mm)
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        seat = hole.clearance(M3, seat="counterbore")
        self.front_screws = Holes(seat, at=[xyz(x=u, y=v) for u, v in MOTOR.pattern() if v.value < 0]).through(
            self.plate.bottom)
        self.back_screws = Holes(seat, at=[xyz(x=u, y=v) for u, v in MOTOR.pattern() if v.value > 0]).through(
            self.plate.bottom)
        self.rod_holes = Holes(hole.bore(ROD_D, fit="slide"),
                               at=[xyz(x=sx * ROD_X, y=0 * mm) for sx in (-1, 1)]).through(self.plate.top)


class ReachStage(Assembly):
    travel: Length = 0 * mm

    def build(self):
        self.frame = Frame()
        self.plate = SplitPlate().at(0 * mm, 0 * mm, PLATE_BOTTOM)
        self.motor = Motor().at(0 * mm, 0 * mm, PLATE_TOP)
        self.coupler = Coupler().at(0 * mm, 0 * mm, COUPLER_BOTTOM)
        self.screw = LeadScrew().at(0 * mm, 0 * mm, SCREW_BOTTOM)
        self.rods = Rod(length=ROD_L).at_each([Pose(sx * ROD_X, 0 * mm, ROD_BOTTOM) for sx in (-1, 1)])
        self.carriage = Carriage().at(0 * mm, 0 * mm, LOWEST + self.travel)

    def checks(self):
        slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, STROKE), at=self.travel,
                           rides=[self.rods, self.screw])
        yield reach(self.plate.front_screws, at=slide.to(0 * mm), name="front, lowered")
        yield reach(self.plate.front_screws, at=slide.to(STROKE), name="front, raised")
        yield reach(self.plate.back_screws, name="back")


__main_part__ = ReachStage
'''


@pytest.fixture(scope="module")
def checks(tmp_path_factory):
    root = Path(shutil.copytree(PROBE, tmp_path_factory.mktemp("d1") / "project",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))
    (root / "parts" / "reach_stage.py").write_text(STAGE)
    import contextlib
    import io

    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["build", "parts/reach_stage.py", "--root", str(root), "--json"])
    return {c["name"]: c for c in json.loads(out.getvalue())["checks"]}


def test_the_front_motor_screws_are_reachable_with_the_carriage_lowered(checks):
    assert checks["front, lowered"]["status"] == "pass", checks["front, lowered"]["message"]


def test_the_raised_carriage_blocks_them(checks):
    raised = checks["front, raised"]
    assert raised["status"] == "fail" and raised["code"] == "tool-blocked", raised
    assert "blocked at carriage at 70mm by carriage" in raised["message"], raised["message"]
    assert "the key" in raised["message"]


def test_the_back_screws_meet_the_spine(checks):
    back = checks["back"]
    assert back["status"] == "fail" and "by frame" in back["message"] and "the hand" in back["message"], back
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_lead_screw.py tests/mech/test_slide.py tests/reach/test_probe.py -q` gives `AttributeError: module 'aicad.kits.mech' has no attribute 'LeadScrewPair'`.

- [ ] **Step 3: `Slide` and `LeadScrewPair`.** `src/aicad/kits/mech/slide.py`:

```python
"""Slides and lead screws (D1 spec §4): one more motion kind for `Train` and `turns`, not a new system. `Slide` is a
part's straight-line motion over a range; `LeadScrewPair` a lead screw and its nut as a `Train` link (travel = lead x
turns; a right-hand screw turned counterclockwise about +z draws its nut toward -z). Pure Python.

    slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, 60 * mm), at=self.travel,
                       carried=[self.bearings, self.tube], rides=[self.rods, self.screw])
    yield mech.turns(self, slide)                               # the whole range, continuous, both ends
    yield reach(self.plate.screws, at=slide.to(60 * mm))        # with the carriage raised

    lead = mech.LeadScrewPair(self.screw, self.nut)
    train = mech.Train([(lead, self.screw, self.nut)], carried=[(self.carriage, self.nut)], rides=[self.rods])
    yield mech.turns(self, train, over=60 * mm)                 # the nut's 60mm: 30 turns of a 2mm lead"""
import math

from aicad.checks import Moved, Shift, short_name
from aicad.core.part import Part, PartPattern
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.spec import GearError

AXES = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0), "-y": (0.0, -1.0, 0.0),
        "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0)}


def expand(items, what: str, source) -> tuple[Part, ...]:
    """Child parts, a part pattern as its instances."""
    out = []
    for item in items:
        if isinstance(item, PartPattern):
            out.extend(item.instances)
        elif isinstance(item, Part):
            out.append(item)
        else:
            raise GearError(f"{what} takes child parts or part patterns (self.bearings), got {value_text(item)}",
                            source=source)
    return tuple(out)


class Slide:
    """`mech.Slide(part, along, range, *, at=None, carried=(), rides=())` (D1 spec §4): `part` (a direct child)
    slides along `along` (`"+x"` ... `"-z"` or a direction, in the assembly's axes) over `range` (low, high), built
    at `at` (default low); `carried` parts move with it (bearings, a nut, a clamped tool); `rides` (rods, a rail,
    the lead screw: what it touches by design) are never swept against the moving parts. `turns(self, slide)`
    proves the whole range; `slide.to(position)` is the slide elsewhere, for `reach(..., at=)`."""

    def __init__(self, part, along, range, *, at=None, carried=(), rides=()):
        source = caller_source()
        if not isinstance(part, Part):
            raise GearError(f"Slide takes a child part (self.carriage), got {value_text(part)}", source=source)
        if isinstance(along, str) and along in AXES:
            vector = AXES[along]
        elif (isinstance(along, (tuple, list)) and len(along) == 3
              and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in along)
              and any(c != 0 for c in along)):
            n = math.sqrt(sum(c * c for c in along))
            vector = tuple(c / n for c in along)
        else:
            raise GearError(f"Slide along is '+x', '-x', '+y', '-y', '+z', '-z' or a direction (x, y, z), got "
                            f"{value_text(along)}", source=source)
        if not isinstance(range, (tuple, list)) or len(range) != 2:
            raise GearError(f"Slide range is (low, high), two lengths, got {value_text(range)}", source=source)
        lo, hi = (require(r, "length", "Slide range", source).value for r in range)
        if not lo < hi:
            raise GearError(f"Slide range is (low, high) with low < high, got {value_text(range)}", source=source)
        position = lo if at is None else require(at, "length", "Slide at", source).value
        if not lo - 1e-9 <= position <= hi + 1e-9:
            raise GearError(f"Slide at {position:g}mm lies outside its range {lo:g} to {hi:g}mm", source=source)
        self.part, self.vector, self.lo, self.hi, self.at = part, vector, lo, hi, position
        self.carried = expand(carried, "Slide carried", source)
        self.rides = expand(rides, "Slide rides", source)

    def __repr__(self) -> str:
        return f"Slide({short_name(self.part)}, {self.lo:g} to {self.hi:g}mm)"

    @property
    def moving(self) -> tuple[Part, ...]:
        return (self.part, *self.carried)

    @property
    def stroke(self) -> Quantity:
        return Quantity(self.hi - self.lo, "length")

    def shift(self, position: float) -> Shift:
        """The motion from where the part is built to `position` (mm along the slide)."""
        return Shift(tuple(round((position - self.at) * c, 12) + 0.0 for c in self.vector))

    def label(self, position: float) -> str:
        return f"{short_name(self.part)} at {position:g}mm"

    def to(self, position) -> Moved:
        """The slide's part and carried parts at `position` (a length along the slide), for `reach(..., at=)`."""
        p = require(position, "length", "Slide.to position", caller_source()).value
        move = self.shift(p)
        return Moved(self.label(p), tuple((m, move) for m in self.moving))


class LeadScrewPair:
    """`mech.LeadScrewPair(screw, nut=None)` (D1 spec §4): a lead screw (`LeadScrew` part, or its spec) and its nut
    (`FlangeNut` or its spec, for the screw's diameter) as a `Train` link: `Train([(lead, self.screw, self.nut)])`.
    The nut travels `lead` per turn along the screw's own axis, toward −z for a right-hand screw turned
    counterclockwise about +z (`travel`)."""

    def __init__(self, screw, nut=None):
        from aicad.parts.data import FlangeNutSpec, LeadScrewSpec

        source = caller_source()
        spec = screw.spec if isinstance(screw, Part) and isinstance(getattr(screw, "spec", None), LeadScrewSpec) \
            else screw
        if not isinstance(spec, LeadScrewSpec):
            raise GearError(f"LeadScrewPair screw is a LeadScrew part or a lead screw spec (parts.lead_screw("
                            f"\"Tr8x2\")), got {value_text(screw)}", source=source)
        nut_spec = nut.spec if isinstance(nut, Part) and isinstance(getattr(nut, "spec", None), FlangeNutSpec) else nut
        if nut_spec is not None:
            if not isinstance(nut_spec, FlangeNutSpec):
                raise GearError(f"LeadScrewPair nut is a FlangeNut part or its spec, got {value_text(nut)}",
                                source=source)
            if abs(nut_spec.thread_d.value - spec.d.value) > 1e-9:
                raise GearError(f"LeadScrewPair: the {nut_spec.name} nut is for a {nut_spec.thread_d.value:g}mm "
                                f"screw, the screw is {spec.name}: a nut for its diameter", source=source)
        self.screw, self.nut, self.hand = spec, nut_spec, spec.thread.hand

    def __repr__(self) -> str:
        return f"LeadScrewPair({self.screw.name})"

    @property
    def lead(self) -> Quantity:
        return self.screw.lead

    def travel(self, angle) -> Quantity:
        """How far the nut moves (along the screw's +z) as the screw turns `angle`."""
        a = require(angle, "angle", "LeadScrewPair.travel angle", caller_source()).value
        h = 1.0 if self.hand == "right" else -1.0
        return Quantity(round(-h * self.lead.value * a / 360.0, 12) + 0.0, "length")
```

- [ ] **Step 4: The train.** In `train.py`:
  - `pair_relation`, first: `if isinstance(pair, LeadScrewPair): h = 1.0 if pair.hand == "right" else -1.0; return "lift", -h * pair.lead.value / (2 * math.pi), 360.0, None`; its docstring adds "lift: a lead screw's nut, mm along the screw's own axis per radian". `_pair_name` returns `"lead"` for one.
  - `Train.__init__(self, links, same_shaft=(), carried=(), rides=())`: a link's pair may be a `LeadScrewPair`; a lift link's b may be a `Slide` (its part is the member, its `carried` join the train's carried parts on that member, its `rides` the train's rides, and its `vector` is the member's direction: `self._along[member] = slide.vector`); `carried` items may hold a part pattern (`expand`ed: each instance carried by the member); `self.rides = expand(rides, "Train rides", source)` plus any slide's. The "drives nothing" refusal reads `{'a rack' if kind == 'travel' else 'a lead screw's nut'}, and it drives nothing: start a link from a gear, a worm or a lead screw`.
  - `driver(member)`: the screw of a lift member's link (`link.a`), else None. `kind()`: `"lift"` documented.
  - `poses`: for a lift link, `out[link.b] = Pose(pa.u, pa.v, pa.n + (factor * math.radians(pa.turn.value)) * mm, 0 * deg)` (a change along the axis from where the nut is placed); `_position(pose, kind)`: `kind == "lift"` reads `pose.n.value`.
- [ ] **Step 5: The sweeps.** In `mech/checks.py`:

```python
STROKE_STEPS = 10  # a stroke's samples (both ends: 11); the kernel bisects between them (D1 Decision 27)
STROKE_FIX = ("the stroke runs into it: shorten the stroke (Slide range=, turns over=), move the part, or leave it out "
              "of the carriage's way")


def _spin(kind: str, amount: Quantity, carrier=None, along=None):
    """A member's motion: a turn (deg) about its own z; a rack's travel (mm) along its own x; a lead screw's nut's
    lift (mm) along its screw's own z (`carrier`), or along `along` (a Slide's direction, a `Shift`)."""
    if kind == "turn":
        return Spin(turn=amount.value)
    if kind == "travel":
        return Spin(shift=(amount.value, 0.0, 0.0))
    if along is not None:
        return Shift(tuple(amount.value * c for c in along))
    return Spin(shift=(0.0, 0.0, amount.value), carrier=carrier)


def _still(assembly, moving, rides) -> tuple:
    """The direct children of `assembly` that do not move, are no `Tool` and are not ridden on (D1 Decision 26)."""
    skip = {id(p) for p in (*moving, *rides)}
    return tuple(c for c in assembly.children.values() if id(c) not in skip and c.kind != "tool")


def _stroke(assembly, translating, rest, at, n: int, span: float, extra, rides, name, source) -> RigidSweep:
    """A continuous straight-line sweep (D1): `at(t)` gives `(label, motions)` for t in [0, 1]; `translating` every
    unit that moves in a straight line (swept against every still child), `rest` other pairs (a gear link's), `span`
    the most any unit moves (mm, the bisection's bound)."""
    ts = tuple(k / n for k in range(n + 1))
    still = _still(assembly, translating + tuple(m for pair in rest for m in pair), rides)
    pairs = tuple((m, s) for m in translating for s in still) + tuple(rest) + tuple(extra)
    if not pairs:
        raise _bad("turns: nothing still to sweep the moving parts against (every other child rides or moves)",
                   source)
    return RigidSweep(steps=tuple(at(t) for t in ts), pairs=pairs, between=at, ts=ts, stroke=span, fix=STROKE_FIX,
                      code="", source=source, name=name)


def _slide_turns(assembly, slide, steps, over, also, name, source) -> RigidSweep:
    """`turns(self, slide)`: its part and carried parts along `slide.vector`, from the range's low end to its high
    (or from where it is built, `over` further), against every still child but its rides."""
    if over is None:
        p0, p1 = slide.lo, slide.hi
    else:
        p0 = slide.at
        p1 = p0 + require(over, "length", "turns over", source).value
    n = STROKE_STEPS if steps is None else _steps(steps, source)

    def at(t: float):
        p = p0 + t * (p1 - p0)
        move = slide.shift(p)
        return slide.label(round(p, 6)), tuple((m, move) for m in slide.moving)

    extra = _also(also, assembly, source, set(slide.moving))
    return _stroke(assembly, slide.moving, (), at, n, abs(p1 - p0), extra, slide.rides,
                   name if name is not None else f"turns({short_name(slide.part)})", source)
```

  In `_train_turns`, when a link is a lift link (`train.kind(link.b) == "lift"`): `over` is required (`turns of a lead-screw train needs over=: the stroke, a length (over=60*mm), or the screw's turn`); a length `over` is `train.input_for(<the first lift member>, over)`; then:

```python
        lifts = [link.b for link in train.links if train.kind(link.b) == "lift"]
        translating = tuple(lifts) + tuple(part for part, member in train.carried if member in lifts)
        rest = tuple((link.a, link.b) for link in train.links if train.kind(link.b) != "lift")
        n = STROKE_STEPS if steps is None else _steps(steps, source)

        def at(t: float):
            d = t * span
            moves = tuple((m, train.kind(m), _spin(train.kind(m), train.motion(m, d * deg), train.driver(m),
                                                    train.along(m))) for m in train.members)
            spins = {m: s for m, _, s in moves}
            held = tuple((part, _follow(spins[member], member)) for part, member in train.carried)
            label = f"{short_name(train.input)} {_signed(d)}deg" + "".join(
                f" ({short_name(m)} {_signed(train.motion(m, d * deg).value, '.4g')}mm)" for m in lifts)
            return label, tuple((m, s) for m, _, s in moves) + held

        stroke = max(abs(train.motion(m, span * deg).value) for m in lifts)
        # the screw turns in place inside its nut and the carriage's clearance: never swept against them
        ridden = train.rides + tuple(m for m in train.members if m not in translating)
        return _stroke(assembly, translating, rest, at, n, stroke, extra, ridden, label_name, source)
```

  with `_follow(motion, member)`: a carried part moves as its member: a `Shift` as itself, a `Spin` with the member's carrier (`Spin(m.turn, m.shift, carrier=m.carrier if m.carrier is not None else member)`; the gear trains' carried parts are unchanged by this: their members' spins have no carrier), `Train.along(member)` the member's slide vector or None, and `label_name` the default name (`turns(<members>)`, as today) or `name`. `turns(...)`: `steps=None` (a pair, a train without a lift link and a planetary read it as 5, as before); a `Slide` second goes to `_slide_turns` (no `mesh`, no `crank`).
- [ ] **Step 6: The kernel's refinement.** `RigidSweep` gains (documented: "`between`, `ts` and `stroke` (D1): a continuous straight-line sweep; `between(t)` gives the step `(label, motions)` at t in [0, 1], `ts` each step's t, `stroke` the most any unit moves over the whole sweep (mm); the kernel bisects between steps by the 1-Lipschitz bound of a translation"):

```python
    between: object = field(default=None, compare=False)
    ts: tuple = ()
    stroke: float = 0.0
```

  In `kernel/measure.py`:

```python
REFINE = 0.1  # mm of stroke: a continuous sweep bisects down to this (D1 Decision 27)


def _refine(node: Built, decl: RigidSweep, ux: _Unit, uy: _Unit, x: Built, y: Built, values: list, axis) -> Sample | None:
    """A continuous sweep's pair between its steps (D1): where two neighbours' distances (or their boxes' gaps,
    lower bounds) sum to no more than the stroke moved between them, the pair may meet there; bisect by
    `decl.between` until it is proved apart or touches, down to `REFINE` of stroke. The first touch, else None."""
    clear = decl.clear.value

    def distance(t: float):
        label, motions = decl.between(t)
        moves = _step_moves(node, decl, motions)
        value, pairs = ux.distance(uy, moves.get(x.part.name), moves.get(y.part.name), axis)
        return label, (0.0 if value <= _EPS else value), pairs

    def walk(t0: float, d0: float, t1: float, d1: float) -> Sample | None:
        moved = (t1 - t0) * decl.stroke
        if d0 + d1 > moved + 2 * clear or moved <= REFINE:
            return None
        tm = (t0 + t1) / 2
        label, dm, pairs = distance(tm)
        if dm <= clear:
            return Sample(label, x.part.path, y.part.path, dm, _midpoint(pairs))
        return walk(t0, d0, tm, dm) or walk(tm, dm, t1, d1)

    for k in range(len(decl.ts) - 1):
        if values[k] <= clear or values[k + 1] <= clear:
            continue  # a step that touches is reported as itself
        hit = walk(decl.ts[k], values[k], decl.ts[k + 1], values[k + 1])
        if hit is not None:
            return hit
    return None
```

  In `sweep_samples`: `continuous = decl.between is not None and decl.stroke > 0`; for each measured pair keep `values[(id(x), id(y))][k]` (the measured distance, or the box gap where a step was skipped: a lower bound); with `prune` and `continuous`, a pair is skipped whole only when every step's box gap exceeds `SWEEP_MARGIN` and every neighbouring two sum past the stroke moved between them (+ 2·`SWEEP_MARGIN`); after the steps, `if continuous:` each pair's `_refine(...)` sample, when one, is appended. In `_rigid_sweep`, the failure's `code=decl.code or None` (a stroke's is a plain failed check).
- [ ] **Step 7: `Rack.for_stroke`.** In `mech/parts.py`'s `Rack`:

```python
    @classmethod
    def for_stroke(cls, spec, stroke, pinion, margin=None) -> Quantity:
        """The rack length that keeps `pinion` (a `GearSpec`) engaged over `stroke` (D1, a G2a carry-over): the
        stroke + the pinion's tip diameter + 2·`margin` (default one transverse pitch), rounded up to whole pitches,
        so the pinion's tip circle stays over teeth at both ends. `spec` a `RackSpec` or the pinion's spec."""
        source = caller_source()
        rack = RackSpec.of(spec) if isinstance(spec, GearSpec) else spec
        if not isinstance(rack, RackSpec) or not isinstance(pinion, GearSpec):
            raise GearError(f"Rack.for_stroke takes a RackSpec (or a pinion's GearSpec) and the pinion's GearSpec, got "
                            f"{value_text(spec)}, {value_text(pinion)}", source=source)
        s = require(stroke, "length", "Rack.for_stroke stroke", source).value
        if not s > 0:
            raise GearError(f"Rack.for_stroke stroke must be more than 0mm, got {stroke}", source=source)
        p = rack.transverse_pitch.value
        m = p if margin is None else require(margin, "length", "Rack.for_stroke margin", source).value
        return math.ceil((s + pinion.tip_d.value + 2 * m) / p - 1e-9) * p * mm
```

- [ ] **Step 8: The load-path note.** `aicad/lints.py`, a `register(LintInfo("load-path", "info", None, "a FlangeNut (aicad.parts) jointed by its flange port whose flange face looks down (its n within 45deg of the assembly's -z): the part it carries hangs from the nut's screws in tension", "put the flange under the carriage so the load bears on it: turn the nut over, its body up through the carriage", origin="kits.mech"))`. `diagnostics.py` `ALLOWABLE` gains `"load-path"` (a comment: "a carriage hung from a lead screw nut's screws (D1)"). In `kernel/lint.py`, `IMPLEMENTED` gains `"load-path": None` and the tree lints `("load-path", _nut_flange_loads)`:

```python
_HANGS = math.cos(math.radians(45.0))  # a flange face looking within 45deg of down carries its part hanging


def _nut_flange_loads(built: Built) -> list[Diagnostic]:
    """`load-path` (D1 spec §4): each joint, anywhere in the tree, of an `aicad.parts.FlangeNut`'s `flange` port
    whose face, as placed, looks down: the part on the other end hangs from the nut's screws."""
    from aicad.kernel.evaluate import port_frame
    from aicad.parts.screws import FlangeNut

    diags = []
    for node in _walk(built):
        for j in node.part.joints:
            for nut, other in ((j.anchor, j.moving), (j.moving, j.anchor)):
                if not (isinstance(nut, Port) and nut.name == "flange" and isinstance(nut.owner, FlangeNut)):
                    continue
                n = port_frame(built, nut).n
                if n[2] > -_HANGS:
                    continue
                carried = other.owner.path.removeprefix(f"{node.part.path}.") if isinstance(other, Port) else "it"
                message = (f"{nut} faces down: {carried} hangs from the nut's screws, in tension; put the flange under "
                           f"the carriage so the load bears on it (turn the nut over, its body up through {carried})")
                diags.append(Diagnostic(INFO, "load-path", str(nut), message, source=getattr(j, "_source", None),
                                        flags=frozenset({j.anchor, j.moving})))
    return diags
```

  Main spec §4.2's lint list gains `load-path` (info) with this measure and fix. `mech/help.py`'s `gears_text()` gains a "Slides and lead screws" section (the module docstring's two snippets, `Rack.for_stroke`, and "a stroke is swept continuously: between samples the kernel bisects until the parts are proved apart"). `mech/__init__.py` exports `Slide`, `LeadScrewPair`.
- [ ] **Step 9: Run the tests:** `uv run pytest tests/mech/test_lead_screw.py tests/mech/test_slide.py tests/reach/test_probe.py tests/mech/test_train.py tests/mech/test_turns.py tests/mech/test_rack.py tests/mech/test_discovery.py tests/test_m2d_help_lints.py -q`. Expected: all pass (G2a's train, rack and turns tests unchanged: their pairs, steps and messages are as before).
- [ ] **Step 10: Commit:**

```bash
git add src/aicad/kits/mech src/aicad/checks.py src/aicad/kernel/measure.py src/aicad/lints.py src/aicad/kernel/lint.py \
  src/aicad/diagnostics.py tests/mech/test_lead_screw.py tests/mech/test_slide.py tests/reach/test_probe.py \
  docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "D1 Task 7: mech.Slide and mech.LeadScrewPair in Train and turns, swept continuously over the stroke; Rack.for_stroke; the load-path note; reach on the D1 probe's stage

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 8: Messages, addressing, `help api`/`materials`, `--no-skills`, `card-available`

**Files:**
- Create: `src/aicad/help_pages.py` (pure), `tests/addressing/__init__.py` (empty), `tests/addressing/parts.py`, `tests/addressing/test_help.py`, `tests/holes/test_teardrop_fix.py`, `tests/test_d1_discovery.py`.
- Modify: `src/aicad/core/features.py` (`Holes.through` :205-217 and `inputs` :230-232: a datum), `src/aicad/kernel/evaluate.py` (the `Holes` branch :1165-1176: a datum's frame; `_drilled` :1517-1520 and `_layout_frame` :1523-1537: a datum has no face ref; the split hint :684-686 gains `ADDRESSING`), `src/aicad/kernel/holes.py` (`_through_length` :208-...: a datum off the body starts at the first material), `src/aicad/core/xyz.py` (`PATTERN` :47-48 gains `ADDRESSING`), `src/aicad/kernel/points.py` (:44-46 the off-plane refusal gains it), `src/aicad/kernel/hole_checks.py` (the count failure :461-464 gains it; `measure_hole_check` :232-241 and `_wall_outcome` :297-325: the round re-reading and the `teardrop=False` fix), `src/aicad/_build.py` (`_card_hints` :433-467: class bodies with `process = "none"` dropped), `src/aicad/cli.py` (`cmd_build` :290-292: cards under `--no-skills` too; `cmd_help` :470-482 and the `help` parser :689-695: `addressing`, `api`, `materials`; the module docstring :55-63), `src/aicad/mcp_server.py` (`build` :436-438; the three URIs after `THREADS_URI` :720 and their resources after :851-853; `INSTRUCTIONS` :149-156: one line; the docstring :57-63), `src/aicad/__init__.py` (nothing new).
- Modify tests: `tests/test_errors.py:282-285` and `:308-311`, `tests/kernel/test_evaluate.py:134-137` (the split-face refusal ends with " (aicad help addressing)": spec §5); `tests/test_meta.py:72-74` (`PURE` gains `"aicad.help_pages"`: the new pure module).

**Interfaces:**
- *Consumes:* Task 1's `MATERIALS` (brass, fr4); `aicad._LAZY`, `aicad.__all__`; the subpackages' `__all__`; `Datum`, `DatumRef` (core/datums.py); `Outline`, `_radial_wall` (hole_checks).
- *Produces:*
  - `aicad.help_pages.ADDRESSING = " (aicad help addressing)"`, `SNIPPETS`, `addressing_text()`, `api_text()`, `materials_text()`.
  - `aicad help addressing|api|materials`; MCP `ADDRESSING_URI = "aicad://reference/addressing"`, `API_URI = "aicad://reference/api"`, `MATERIALS_URI = "aicad://reference/materials"`.
  - `Holes(...).through(<a Datum>)`: drilled from its plane along −n.
  - an insert or pilot wall failure on a teardrop whose round hole would pass ends "...: Holes(..., teardrop=False) keeps it round".

- [ ] **Step 1: Write the failing tests.** `tests/addressing/parts.py` (the page's worked part file: every snippet in `help_pages.SNIPPETS` appears here verbatim):

```python
"""The addressing page's snippets, each in a part that builds clean (D1 Task 8, spec §5)."""
from aicad import M3, M3_HEATSET, Assembly, Box, Cylinder, Datum, Holes, Part, Pose, hole, mm, screw_fits, xyz


class Base(Part):
    """A 40 x 20 x 10mm base; a pedestal across its top splits that face in two, so its nut traps are drilled from
    a datum frame on the face's plane."""

    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 10 * mm)
        self.pedestal = Box(6 * mm, 20 * mm, 6 * mm).on(self.block.top)
        self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.left_trap = Holes(hole.nut_trap(M3), at=[xyz(x=-12 * mm, y=0 * mm)]).through(self.top_plane)
        self.right_trap = Holes(hole.nut_trap(M3), at=[xyz(x=12 * mm, y=0 * mm)]).through(self.top_plane)
        self.mark = Holes(1 * mm, 1 * mm).through(self.pedestal.face("+x"))
        self.port("seat", self.top_plane)


class Pad(Part):
    """A 12 x 20 x 3mm pad, an M3 clearance hole at its centre."""

    process = "fdm"

    def build(self):
        self.slab = Box(12 * mm, 20 * mm, 3 * mm)
        self.screw = Holes(hole.clearance(M3)).through(self.slab.top)


class Joined(Assembly):
    def build(self):
        self.base = Base()
        self.pads = Pad().at_each([Pose(-12 * mm, 0 * mm, 10 * mm), Pose(12 * mm, 0 * mm, 10 * mm)])

    def checks(self):
        yield screw_fits(M3, 10 * mm, through=self.pads[0].screw, into=self.base.left_trap)
        yield screw_fits(M3, 10 * mm, through=self.pads[1].screw, into=self.base.right_trap)


class Plate(Part):
    """Two bosses placed on a face by xyz poses (no z), an insert in each: a pattern's faces each take (u, v)."""

    process = "fdm"

    def build(self):
        self.plate = Box(50 * mm, 30 * mm, 4 * mm)
        self.bosses = Cylinder(4 * mm, 6 * mm).on(self.plate.top).at_each([xyz(x=-15 * mm, y=0 * mm), xyz(x=15 * mm, y=0 * mm)])
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.bosses.top)
```

`tests/addressing/test_help.py`:

```python
"""`aicad help addressing` (D1 Task 8, spec §5): one page, every snippet in it built (tests/addressing/parts.py); the
refusals that touch its rules end "(aicad help addressing)"; Holes.through(<a datum>) drills from its plane."""
from pathlib import Path

import pytest

from aicad import Box, Holes, Part, build, hole, M3, mm, xyz
from aicad.help_pages import ADDRESSING, SNIPPETS, addressing_text
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import volume
from aicad.profile import Profile
from tests.addressing.parts import Base, Joined, Plate

FDM = Profile(process="fdm")
WORKED = (Path(__file__).parent / "parts.py").read_text(encoding="utf-8")


def test_every_snippet_is_in_the_page_and_the_worked_file():
    text = addressing_text()
    for snippet in SNIPPETS:
        assert snippet in text and snippet in WORKED, snippet
    for rule in ("split", "xyz", "at_each", "Pose", "through(", "port", "screw_fits", "one through hole per into hole"):
        assert rule in text, rule


@pytest.mark.parametrize("part", [Joined, Plate], ids=lambda c: c.__name__)
def test_the_worked_parts_build_clean(part):
    result = build(part(), FDM)
    assert result.ok, [d.message for d in result.diagnostics]
    assert not [d for d in result.diagnostics if d.level in ("error", "warning")], \
        [(d.code, d.message) for d in result.diagnostics]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]


def test_holes_through_a_datum_drill_from_its_plane():
    with_traps, plain = evaluate(Base()), evaluate(type("NoTraps", (Base,), {"build": _no_traps})())
    assert volume(plain.body.shape) - volume(with_traps.body.shape) > 2 * 30  # two traps (pockets and bores)


def _no_traps(self):
    self.block = Box(40 * mm, 20 * mm, 10 * mm)
    self.pedestal = Box(6 * mm, 20 * mm, 6 * mm).on(self.block.top)


def test_a_split_face_refusal_ends_with_the_page():
    class Split(Part):
        def build(self):
            self.block = Box(40 * mm, 20 * mm, 10 * mm)
            self.pedestal = Box(6 * mm, 20 * mm, 6 * mm).on(self.block.top)
            self.cap = Box(4 * mm, 4 * mm, 2 * mm).on(self.block.top)

    from aicad.refs.faceset import ReferenceCardinalityError

    with pytest.raises(ReferenceCardinalityError) as exc:
        evaluate(Split())
    assert exc.value.message.endswith(ADDRESSING), exc.value.message


def test_an_xyz_on_a_pattern_ends_with_the_page():
    from aicad.core.xyz import PointError

    class Pattern(Plate):
        def build(self):
            super().build()
            self.more = Holes(hole.clearance(M3), at=[xyz(x=1 * mm, y=1 * mm)]).through(self.bosses.top)

    with pytest.raises(PointError) as exc:
        Pattern().record()
    assert exc.value.message.endswith(ADDRESSING), exc.value.message
```

`tests/holes/test_teardrop_fix.py`:

```python
"""A teardropped hole that fails a wall check names teardrop=False when the round hole would pass (D1 Task 8, spec
§5, §9.3): the D1 probe's insert in an upright wall, its teardrop's point 1.48mm under the top, round 1.9mm."""
from aicad import M3_HEATSET, Box, Holes, Part, build, hole, mm, xyz
from aicad.profile import Profile

FDM = Profile(process="fdm")


class Spine(Part):
    process = "fdm"
    teardrop = True

    def build(self):
        self.wall = Box(30 * mm, 10 * mm, 30 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=0 * mm, z=26 * mm)],
                             teardrop=self.teardrop).through(self.wall.back)


def test_the_teardrops_failure_names_teardrop_false():
    [check] = [c for c in build(Spine(), FDM).checks if c.name == "inserts: insert wall"]
    assert check.status == "fail" and "Holes(..., teardrop=False) keeps it round" in check.message, check.message


def test_round_it_passes():
    [check] = [c for c in build(type("Round", (Spine,), {"teardrop": False})(), FDM).checks
               if c.name == "inserts: insert wall"]
    assert check.status == "pass", check.message
```

`tests/test_d1_discovery.py`:

```python
"""D1's discovery (Task 8, spec §5, §9.3): help addressing, api and materials in the CLI and MCP alike;
--no-skills drops the cards block too; card-available skips a bought-in part's class body."""
import contextlib
import io
import json

import pytest

from aicad.cli import main
from aicad.help_pages import addressing_text, api_text, materials_text


def _cli(*argv) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main([str(a) for a in argv])
    return code, out.getvalue()


@pytest.mark.parametrize("topic, text", [("addressing", addressing_text), ("api", api_text),
                                         ("materials", materials_text)])
def test_aicad_help_prints_the_page(topic, text):
    code, out = _cli("help", topic)
    assert code == 0 and out == text() + "\n"


def test_the_mcp_serves_the_same_pages():
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import ADDRESSING_URI, API_URI, INSTRUCTIONS, MATERIALS_URI, create_server

    server = create_server()
    for uri, text in ((ADDRESSING_URI, addressing_text), (API_URI, api_text), (MATERIALS_URI, materials_text)):
        [served] = list(anyio.run(server.read_resource, uri))
        assert served.content == text()
    assert ADDRESSING_URI in INSTRUCTIONS


def test_help_api_lists_names_by_area():
    text = api_text()
    assert "checks (aicad.checks, aicad.reach):" in text and "reach" in text.split("checks (")[1].splitlines()[0]
    assert any(line.startswith("aicad.parts: ") and "Nema" in line and "LM8UU" in line for line in text.splitlines())
    assert any(line.startswith("aicad.kits.mech: ") and "Slide" in line for line in text.splitlines())


def test_help_materials_lists_densities():
    lines = materials_text().splitlines()
    assert "  brass  8.5g/cm³" in lines and "  fr4  1.85g/cm³" in lines and "  petg  1.27g/cm³" in lines


PLATE = '''"""A plate for a NEMA 17 stepper (the card's face)."""
from aicad import M3, Box, Holes, Part, clearance, mm
from aicad.cards import nema_motor

SPEC = nema_motor.face(17)


class Plate(Part):
    def build(self):
        self.plate = Box(60 * mm, 60 * mm, 5 * mm)
        self.pilot = Holes(SPEC.pilot_hole()).through(self.plate.top)
        self.holes = Holes(clearance(M3), at=SPEC.pattern()).through(self.plate.top)
        self.follows(SPEC, pilot=self.pilot, holes=self.holes)
'''

BOUGHT = '''"""A bracket."""
from aicad import Box, Part, mm


class Motor(Part):
    """A NEMA 17 stepper, bought in: its body only."""

    process = "none"
    material = "steel"

    def build(self):
        self.body = Box(42.3 * mm, 42.3 * mm, 40 * mm)
'''


@pytest.fixture
def project(tmp_path):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\nmaterial = "petg"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "plate.py").write_text(PLATE)
    (tmp_path / "parts" / "motor.py").write_text(BOUGHT)
    return tmp_path


def test_no_skills_drops_the_cards_block_too(project):
    _, out = _cli("build", "parts/plate.py", "--root", project)
    assert any(line.startswith("cards: nema_motor") for line in out.splitlines()), out
    _, out = _cli("build", "parts/plate.py", "--root", project, "--no-skills")
    assert "cards:" not in out and "[ ]" not in out, out


def test_card_available_skips_a_bought_in_parts_class(project):
    _, out = _cli("build", "parts/motor.py", "--root", project, "--json")
    assert "card-available" not in [d["code"] for d in json.loads(out)["diagnostics"]]
    (project / "parts" / "motor.py").write_text(BOUGHT.replace('"""A bracket."""', '"""A bracket for a NEMA 17."""'))
    _, out = _cli("build", "parts/motor.py", "--root", project, "--json")
    assert "card-available" in [d["code"] for d in json.loads(out)["diagnostics"]]
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/addressing tests/holes/test_teardrop_fix.py tests/test_d1_discovery.py -q` gives `ModuleNotFoundError: No module named 'aicad.help_pages'`.

- [ ] **Step 3: The pages.** `src/aicad/help_pages.py`:

```python
"""`aicad help addressing`, `aicad help api` and `aicad help materials` (D1 spec §5): how faces, patterns, points and
frames are named and when each is refused (every snippet built by tests/addressing/test_help.py, in
tests/addressing/parts.py); the exported names by area; the materials and their densities. The CLI prints them and
the MCP server serves them (aicad://reference/addressing, /api, /materials). Pure Python."""
from importlib import import_module

ADDRESSING = " (aicad help addressing)"  # the end of every refusal that touches the page's rules

SNIPPETS = (
    'self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")',
    "Holes(hole.nut_trap(M3), at=[xyz(x=-12 * mm, y=0 * mm)]).through(self.top_plane)",
    'self.mark = Holes(1 * mm, 1 * mm).through(self.pedestal.face("+x"))',
    'self.port("seat", self.top_plane)',
    "Cylinder(4 * mm, 6 * mm).on(self.plate.top).at_each([xyz(x=-15 * mm, y=0 * mm), xyz(x=15 * mm, y=0 * mm)])",
    "Holes(hole.insert(M3_HEATSET)).through(self.bosses.top)",
    "Pad().at_each([Pose(-12 * mm, 0 * mm, 10 * mm), Pose(12 * mm, 0 * mm, 10 * mm)])",
    "screw_fits(M3, 10 * mm, through=self.pads[0].screw, into=self.base.left_trap)",
)

_LINES = (
    "aicad addressing: how faces, patterns, points and frames are named, and when each is refused",
    "",
    "Faces by role: a feature's faces are its roles (aicad help features): self.block.top, self.pedestal.side;",
    "  a scoped selector picks a feature's face by the way it faces: " + SNIPPETS[2],
    "",
    "A face split by a later feature is its pieces: a union across it (a pedestal on a plate's top), a cut through it.",
    "  .on(face), joint() and Holes.through(face) need one face, so they refuse it (reference-cardinality, naming",
    "  the split); gap(), distance() and aicad measure take the pieces as they are.",
    "  Anchor on a datum on that plane instead, and drill or place from it:",
    "    " + SNIPPETS[0],
    "    " + SNIPPETS[1] + "  (Holes.through(<a datum>): drilled from its plane along -n)",
    "",
    "Points: (u, v) offsets on one face's frame, or xyz(x=, y=, z=) in the part's own axes.",
    "  xyz on one face: give the in-plane coordinates; the one along the face's normal may be left out, and a point",
    "  more than 0.01mm off the face's plane is refused (bad-point).",
    "  xyz on a pattern of faces (bosses' tops) is refused: each face has its own (u, v); give (u, v) offsets, or none",
    "  for the faces' centres:",
    "    " + SNIPPETS[5],
    "",
    "Placing several: .at_each([Pose(x, y, z, turn), ...]) places copies in the part's own axes (z allowed):",
    "    " + SNIPPETS[6],
    "  .on(face).at_each([xyz(...)]) places on a face: its xyz take no z (the face's plane is the z):",
    "    " + SNIPPETS[4],
    "",
    "Frames: Datum.frame(at=, normal=, turn=) is a frame of the part's own; Datum.offset(face, h) one parallel to a face.",
    "",
    "Ports and names: a part has one namespace for its features, children, params and ports; a port names a frame",
    "  for its parent (a face, a datum, a Holes pattern); inside the part use the face itself, outside joint() the",
    "  ports (joint(self.base.seat, self.lid.underside)); a child's port is never a feature's input.",
    "    " + SNIPPETS[3],
    "",
    "screw_fits pairs one through hole per into hole, each with its nearest: as many holes on each side, of direct",
    "  children (a pattern instance's: self.pads[0].screw); a pattern of pads screwed down takes one screw_fits each:",
    "    " + SNIPPETS[7],
)


def addressing_text() -> str:
    return "\n".join(_LINES)


# The areas `aicad help api` groups aicad's own names by: module -> area.
_AREAS = {
    "aicad.core.features": "features", "aicad.core.sketch": "features", "aicad.core.datums": "features",
    "aicad.thread.feature": "features", "aicad.core.boolean": "assemblies and tools", "aicad.core.part": "parts and assemblies",
    "aicad.core.pattern": "placement", "aicad.core.xyz": "placement", "aicad.core.stack": "placement",
    "aicad.checks": "checks (aicad.checks, aicad.reach)", "aicad.reach": "checks (aicad.checks, aicad.reach)",
    "aicad.thread.mate": "checks (aicad.checks, aicad.reach)", "aicad.catalog": "hardware (aicad.catalog)",
    "aicad.core.units": "units", "aicad._build": "building", "aicad.project": "building",
    "aicad.kernel.evaluate": "building", "aicad.diagnostics": "building",
}
_SUBPACKAGES = ("aicad.parts", "aicad.hole", "aicad.thread", "aicad.kits.mech", "aicad.cards")


def api_text() -> str:
    """aicad's exported names by area (`from aicad import ...`), then each subpackage's own (`__all__`)."""
    import aicad

    groups: dict[str, list[str]] = {}
    for name in sorted(aicad.__all__, key=str.lower):
        module = aicad._LAZY.get(name, f"aicad.{name}")
        groups.setdefault(_AREAS.get(module, "subpackages (aicad.<name>)"), []).append(name)
    lines = ["aicad's names by area: from aicad import <name>; each subpackage by its own import", ""]
    lines += [f"{area}: {', '.join(names)}" for area, names in groups.items()]
    lines.append("")
    for sub in _SUBPACKAGES:
        lines.append(f"{sub}: {', '.join(sorted(getattr(import_module(sub), '__all__', ()), key=str.lower))}")
    return "\n".join(lines)


def materials_text() -> str:
    """The built-in materials and their densities; a project's [materials.<name>] adds one or overrides it."""
    from aicad.process import MATERIALS

    lines = ["aicad materials: a part's material = \"<name>\" (or [project] material); mass = volume x density", ""]
    lines += [f"  {name}  {density:g}g/cm³" for name, density in MATERIALS.items()]
    lines += ["", "  your own, in project.toml: [materials.<name>] density = \"1.2g/cm3\" (it overrides a built-in of "
              "that name); [material] density = ... for parts that name none"]
    return "\n".join(lines)
```

  (`import_module("aicad.cards")` and `"aicad.kits.mech"` are pure. If a subpackage lacks `__all__`, it is listed empty: `tests/test_d1_discovery.py` pins the three that matter.)

- [ ] **Step 4: `through(<a datum>)`.** `Holes.through`, first:

```python
        from aicad.core.datums import Datum, DatumRef  # datums imports features: here, when called

        if isinstance(face, (Datum, DatumRef)):  # D1: drilled from the datum's plane along -n
            self._check_mutable()
            self.target, self.faces, self.pattern = face, (face,), False
            return self
```

  `inputs()`: `[r for face in self.faces for r in ([DatumRef(face, None)] if isinstance(face, Datum) else [face] if isinstance(face, DatumRef) else _face_refs(self, face))]`. In `kernel/evaluate.py`'s `Holes` branch, `frames = [_drill_frame(body, face, feature, datums, roles) for face in feature.faces]` with:

```python
def _drill_frame(body, face, feature, datums, roles) -> Frame:
    """The frame a `Holes` drills from: a face's flat frame, or a datum's own (D1)."""
    if isinstance(face, (Datum, DatumRef)):
        datum, index = (face.datum, face.index) if isinstance(face, DatumRef) else (face, None)
        return datums[(datum, index)]
    return _flat_frame_on(body, face, feature, roles)
```

  `_drilled` pairs a datum with `None` (no face ref) and `_layout_frame` returns `frame` when `ref is None`. In `kernel/holes.py`'s `_through_length`, when no piece touches the drilled plane (`starting` empty) and `feature.faces[0]` is a datum, the hole starts at the nearest piece along the axis (`starting = [min(pieces)[1]]`, its `lo` added to the length) instead of going through everything.

- [ ] **Step 5: The messages.** `ADDRESSING` joins: the split hint in `evaluate.py` (`... aicad measure take its {n} pieces as they are" + ADDRESSING`), `core/xyz.py`'s `PATTERN` (`"...or place on one face" + ADDRESSING`, importing `ADDRESSING` from `aicad.help_pages`: pure, no cycle: `help_pages` imports nothing at load), the off-plane refusal in `kernel/points.py` (`"...or leave out the coordinate along the normal" + ADDRESSING`), and `hole_checks`' count failure (`"...: each screw needs one of each" + ADDRESSING`). Edit the three exact tests: `tests/test_errors.py:282-285`, `:308-311`, `tests/kernel/test_evaluate.py:134-137` append `" (aicad help addressing)"` to the expected strings (reason: spec §5, the refusals that touch the page end with it).

- [ ] **Step 6: The teardrop fix.** In `measure_hole_check`'s wall branch, keep each hole's round reading too when its outline is a teardrop (`outline.overhang is not None`): `round_readings.append(_radial_wall(rays, a, depth, Outline(outline.r)))`. `_wall_outcome` gains `round_worst: Reading | None`; when the teardrop fails and `round_worst` passes (`round_worst.value >= minimum.value - 1e-6`), its fix is `f"the teardrop's point thins it (round, it leaves {round(round_worst.value, 2):g}mm): Holes(..., teardrop=False) keeps it round"`, before the move/material fixes.

- [ ] **Step 7: The CLI and the MCP server.**
  - `cmd_build`: `if not args.no_skills: _print(skills_lines(...)); _print(cards_lines(...))` (both under it); `NO_SKILLS_HELP` says "and the cards block". `mcp_server.build`: `lines += cards_lines(...)` moves under `if skills:`.
  - `cmd_help`: `texts` gains `"addressing": addressing_text, "api": api_text, "materials": materials_text`; the parser's `choices` gains the three; its help text: "'addressing' how faces, patterns, points and frames are named and when each is refused; 'api' the exported names by area; 'materials' the materials and their densities". The docstring's `aicad help` line lists them.
  - `mcp_server.py`: `ADDRESSING_URI`, `API_URI`, `MATERIALS_URI` and three `server.resource(...)` registrations (descriptions: "how faces, patterns, points and frames are named and when each is refused (the text of aicad help addressing)", "aicad's exported names by area (aicad help api)", "the built-in materials and their densities (aicad help materials)"); `INSTRUCTIONS` gains, before "Start with the designing-an-object skill": "Bought-in parts (motors, couplers, lead screws, rods, linear and ball bearings, rails) are modelled in aicad.parts with sourced sizes: aicad catalog lm8uu. How faces, patterns and points are named: aicad://reference/addressing."
- [ ] **Step 8: `card-available`.** In `_build.py`:

```python
def _bought_in_spans(file: str) -> list[tuple[int, int]]:
    """The line spans of the class bodies in `file` that assign `process = "none"` (D1 spec §5: a bought-in part's
    docstring names its standard without designing to it); none when it does not parse."""
    try:
        module = ast.parse(Path(file).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return []
    spans = []
    for node in ast.walk(module):
        if isinstance(node, ast.ClassDef) and any(
                isinstance(s, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "process" for t in s.targets)
                and isinstance(s.value, ast.Constant) and s.value.value == "none" for s in node.body):
            spans.append((node.lineno, node.end_lineno))
    return spans
```

  and in `_card_hints`: `segments = [s for file in _source_files(tree) for s in _text_segments(file) if not any(lo <= s[1] <= hi for lo, hi in _bought_in_spans(file))]` (the spans read once per file).

- [ ] **Step 9: Run the tests:** `uv run pytest tests/addressing tests/holes/test_teardrop_fix.py tests/test_d1_discovery.py tests/test_errors.py tests/kernel/test_evaluate.py tests/test_meta.py tests/layout/test_xyz.py tests/holes/test_checks.py tests/holes/test_screw_fits.py tests/test_skill_pointers.py tests/cards/test_card_available.py tests/test_mcp_guides.py tests/test_reference.py -q`. Expected: all pass.
- [ ] **Step 10: Commit:**

```bash
git add src/aicad/help_pages.py src/aicad/core src/aicad/kernel src/aicad/_build.py src/aicad/cli.py src/aicad/mcp_server.py \
  tests/addressing tests/holes/test_teardrop_fix.py tests/test_d1_discovery.py tests/test_errors.py tests/kernel/test_evaluate.py \
  tests/test_meta.py
git commit -m "D1 Task 8: aicad help addressing (built snippets), api and materials; Holes.through(<datum>); refusals end (aicad help addressing); the teardrop=False fix; --no-skills drops the cards block; card-available skips bought-in classes

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 9: The skills, `examples/stage` and the README

**Files:**
- Create: `src/aicad/skills/building-mechanisms/` (`SKILL.md`, `aicad.toml`, `resources/decisions.md`, `resources/numbers.md`, `resources/sounds-like.md`, `example/project.toml`, `example/parts/slide.py`), `examples/stage/` (`project.toml`, `.gitignore`, `parts/frame.py`, `parts/plate.py`, `parts/carriage.py`, `parts/stage.py`), `tests/skills/__init__.py` (empty), `tests/skills/recipes.py`, `tests/skills/test_d1_recipes.py`.
- Modify: `src/aicad/skills/fitting-parts/SKILL.md` (two rows in "Decide first": a nut held captive, a linear bearing), `src/aicad/skills/fitting-parts/resources/decisions.md` (LM8UU retention; a shaft's axial stack with 608 shoulders), `src/aicad/skills/designing-for-fdm/resources/decisions.md` and `resources/numbers.md` (nut traps and their print orientation), `src/aicad/skills/housing-electronics/resources/decisions.md` (a board above a part that fills the footprint: hang it from the lid), `README.md` (an "aicad.parts" section; the examples list; the gearbox's and slide's "Follows" lines gain `building-mechanisms`).
- Modify tests: `tests/test_skills.py:21-22` (`NAMES` gains `building-mechanisms`), `:28-46` (`CHECK_IDS` gains its ids), `:48-62` (`MATCHES` gains its match), `tests/skill_blocks.py:7-23` (`IDS` gains its ids), `tests/test_m2c_examples.py:31` (`PROJECTS` gains `"stage"`) and `:76-79` (the examples' set gains `"stage"`): each the new skill or example, spec §6.

**Interfaces:**
- *Consumes:* everything above: `aicad.parts`, `hole.nut_trap`, `hole.bore(..., shoulder=)`, `reach`, `mech.Slide`, `mech.LeadScrewPair`, `mech.Train`, `mech.turns`, `Stack`.
- *Produces:* the skill `building-mechanisms` (Check ids `bought-in`, `guide-rods`, `bearing-retention`, `lead-screw`, `motor-mount`, `stroke`, `reach`, `nut-traps`, `load-path`; match `kits = ["mech"]`, `hardware = ["motor", "linear_bearing", "lead_screw", "flange_nut", "rod", "rail", "carriage", "shaft_support", "bearing_block", "coupler", "pillow_block"]`); `examples/stage`; the recipes, each a part in `tests/skills/recipes.py` that builds clean.

- [ ] **Step 1: Write the failing tests.** `tests/skills/recipes.py` holds one part per recipe (spec §6), each written as the skill's resource shows it:

```python
"""The D1 recipes (spec §6), each as the skills' resources write it, built by tests/skills/test_d1_recipes.py."""
from aicad import (M3, Assembly, Box, Datum, Holes, Part, Pose, Stack, build, hole, joint, mm, no_interference,
                   reach, screw_fits, xyz)
from aicad.kits import mech
from aicad.parts import B608, LM8UU, BallBearing, FlangeNut, LeadScrew, LinearBearing, Nema, Rod
from aicad.cards import nema_motor

MOTOR = nema_motor.face(17)


class RodBlock(Part):
    """Guide rods: one rod fixed (a press seat), the other floating (a slide bore 0.4mm over): the pair never binds.
    Each rod clamped by an M3 into a nut trap across a slit."""

    process = "fdm"

    def build(self):
        self.block = Box(80 * mm, 20 * mm, 16 * mm)
        self.fixed = Holes(hole.bore(8 * mm, fit="press"), 12 * mm, at=[xyz(x=-26 * mm, y=0 * mm)]).through(self.block.top)
        self.floating = Holes(hole.bore(8 * mm, fit="slide"), 12 * mm, at=[xyz(x=26 * mm, y=0 * mm)]).through(
            self.block.top)
        self.clamp = Holes(hole.nut_trap(M3, slot="+v", inset=4 * mm), at=[xyz(x=-14 * mm, z=8 * mm)]).through(
            self.block.front)


class BearingHousing(Part):
    """LM8UU retention: two press pockets from either end with a 4mm lip between (shoulder=True): no clip, no glue."""

    process = "fdm"

    def build(self):
        self.body = Box(24 * mm, 24 * mm, 52 * mm)
        self.upper = Holes(hole.bore(LM8UU, fit="press", shoulder=True)).through(self.body.top)
        self.lower = Holes(hole.bore(LM8UU, fit="press", shoulder=True)).through(self.body.bottom)


class MotorMount(Part):
    """A motor mount: a plate made to the card, the pilot through it, the screws counterbored from below."""

    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        self.plate = Box(60 * mm, 60 * mm, 8 * mm)
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=u, y=v) for u, v in MOTOR.pattern()]
                            ).through(self.plate.bottom)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 8 * mm), normal="+z")
        self.port("seat", self.seat)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)


class MotorAndScrew(Assembly):
    """The lead screw fixed at one end only: the motor's coupler holds it, its free end in a loose guide below."""

    def build(self):
        self.mount = MotorMount()
        self.motor = Nema(17)
        joint(self.mount.seat, self.motor.face)

    def checks(self):
        yield screw_fits(M3, 8 * mm, through=self.mount.screws, into=self.motor.screws)
        yield reach(self.mount.screws)


class Lid(Part):
    """A board above a part that fills the footprint: its standoffs hang from the lid (printed lid-down), not from
    the floor."""

    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        self.top = Box(60 * mm, 40 * mm, 2 * mm)
        self.posts = Box(6 * mm, 6 * mm, 8 * mm).at_each([xyz(x=x * mm, y=y * mm, z=-8 * mm) for x in (-20, 20)
                                                          for y in (-12, 12)])


class ShaftStack(Part):
    """A shaft's axial stack with 608 shoulders: a Stack of the bearing, a spacer as wide as NSK's minimum shoulder
    (10mm) and under its inner ring's 12.2mm, and the next bearing."""

    process = "fdm"
    STACK = Stack(lower=B608.width, spacer=4 * mm, upper=B608.width)

    def build(self):
        self.spacer = Box(11 * mm, 11 * mm, self.STACK["spacer"][1] - self.STACK["spacer"][0])

    def checks(self):
        from aicad import check

        yield check("the spacer bears on the inner rings only (10 to 12.2mm)",
                    B608.shaft_shoulder <= 11 * mm <= B608.shaft_shoulder_max)
```

`tests/skills/test_d1_recipes.py`:

```python
"""Every D1 recipe (spec §6) is in its skill's resources and builds clean (tests/skills/recipes.py)."""
import pytest

from aicad import build, skills
from aicad.profile import Profile
from tests.skills import recipes

FDM = Profile(process="fdm")
RECIPES = {  # the skill whose resource shows it, a line it shows, the part
    "guide rods": ("building-mechanisms", 'hole.bore(8 * mm, fit="slide")', recipes.RodBlock),
    "LM8UU retention": ("fitting-parts", 'hole.bore(LM8UU, fit="press", shoulder=True)', recipes.BearingHousing),
    "rod clamping": ("building-mechanisms", 'hole.nut_trap(M3, slot="+v", inset=4 * mm)', recipes.RodBlock),
    "lead screws": ("building-mechanisms", "fixed at one end only", recipes.MotorAndScrew),
    "motor mounts": ("building-mechanisms", 'hole.clearance(M3, seat="counterbore")', recipes.MotorAndScrew),
    "a board above a full footprint": ("housing-electronics", "hang it from the lid", recipes.Lid),
    "a shaft's axial stack": ("fitting-parts", "Stack(lower=B608.width", recipes.ShaftStack),
    "nut traps": ("designing-for-fdm", "hole.nut_trap(M3)", recipes.RodBlock),
    "tool reach": ("building-mechanisms", "reach(self.mount.screws)", recipes.MotorAndScrew),
}


@pytest.mark.parametrize("recipe", sorted(RECIPES))
def test_each_recipe_is_in_its_skill(recipe):
    skill, line, _ = RECIPES[recipe]
    text = skills.resource_text(skill, "decisions.md")
    assert line in text, (skill, line)


@pytest.fixture(scope="module")
def built():
    return {cls: build(cls(), FDM) for cls in {part for _, _, part in RECIPES.values()}}


@pytest.mark.parametrize("recipe", sorted(RECIPES))
def test_each_recipe_builds_clean(built, recipe):
    result = built[RECIPES[recipe][2]]
    assert result.ok, [d.message for d in result.diagnostics]
    assert not [d for d in result.diagnostics if d.level == "error"]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
```

  Edit `tests/test_skills.py`: `NAMES` gains `"building-mechanisms"` (sorted second); `CHECK_IDS["building-mechanisms"] = ["bought-in", "guide-rods", "bearing-retention", "lead-screw", "motor-mount", "stroke", "reach", "nut-traps", "load-path"]`; `MATCHES["building-mechanisms"] = skills.Match(kits=("mech",), hardware=("motor", "linear_bearing", "lead_screw", "flange_nut", "rod", "rail", "carriage", "shaft_support", "bearing_block", "coupler", "pillow_block"))`; `tests/skill_blocks.py` `IDS` the same ids. `tests/test_m2c_examples.py`: `PROJECTS` and the examples' set gain `"stage"` (`# D1 Task 9: the stage`).

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/skills tests/test_skills.py -q` gives `assert 'hole.bore(8 * mm, fit="slide")' in ...` for the missing skill (and `test_the_package_holds_exactly_these_skills` for the new name).

- [ ] **Step 3: The skill.** `src/aicad/skills/building-mechanisms/aicad.toml`:

```toml
[match]
kits = ["mech"]
hardware = ["motor", "linear_bearing", "lead_screw", "flange_nut", "rod", "rail", "carriage", "shaft_support",
            "bearing_block", "coupler", "pillow_block"]
```

  `SKILL.md` (≤ 130 lines; the binding Check list, then the steps; the recipes live in `resources/decisions.md`):

```markdown
---
name: building-mechanisms
description: Use when a design moves (a carriage on rods or a rail, a lead screw, a motor driving a shaft, a stage, a slide) or takes bought-in motion parts (a stepper, a coupler, LM8UU bearings, rods, a flange nut, 608s): place the bought-in parts from aicad.parts, prove the stroke with mech.Slide or a lead-screw Train, and every screw's reach.
---

# Building mechanisms

A mechanism is mostly bought-in parts held in the right places by printed ones. Place each bought-in part as a
part (aicad.parts: Nema, Coupler, LeadScrew, FlangeNut, Rod, LinearBearing, BallBearing, Rail, Carriage), never
from memory: its sizes are sourced, and its body lets aicad check interference and measure against it. Then prove
the motion over its whole stroke, and that every screw can be reached once the parts are together.

## Check

- [ ] bought-in: Every bought-in part is an aicad.parts part (or its spec), placed by its ports; no bought-in size is typed from memory (aicad catalog lm8uu); a typical value (a coupler, a T8 nut) is labelled so in the docstring.
- [ ] guide-rods: Two parallel rods: one fixed (a press seat) and one floating (a slide bore), so they never bind; each rod clamped or pressed at both ends.
- [ ] bearing-retention: Each LM8UU is held: a press pocket with a shoulder (hole.bore(LM8UU, fit="press", shoulder=True)), two from either end with a lip between; its under-seat check passes.
- [ ] lead-screw: The lead screw is fixed at one end only (the motor's coupler), its other end free or in a loose guide; the nut floats or the coupler is flexible.
- [ ] motor-mount: The motor's plate follows the nema_motor card (self.follows); its screws pass screw_fits into the motor (at most the threads' 4.5mm); the plate is PETG or ABS, never PLA.
- [ ] stroke: The stroke is proved over its whole range: mech.turns(self, slide) or mech.turns(self, train, over=stroke), the carried parts with it; no parameter-sweep builds.
- [ ] reach: Every screw passes reach() (at the carriage's position it is driven from: at=slide.to(...)), or the docstring says why the conservative check is wrong there.
- [ ] nut-traps: A nut is held in hole.nut_trap (screw_fits into it), its print orientation stated: a top-loaded pocket opens away from the bed, a captive one has its slot.
- [ ] load-path: A load hangs from no screw in tension: a flange nut's flange under the carriage (no load-path note).

## Steps

1. List the bought-in parts and find each: aicad catalog <name> gives its sizes, sources and how to place it.
2. Lay the axis out from the bought-in parts' own ports: the motor's face on its plate (joint(self.plate.seat,
   self.motor.face)), the coupler on its shaft (joint(self.motor.shaft_tip, self.coupler.seat_a)), the lead screw
   in the coupler (joint(self.coupler.seat_b, self.screw.top)); the nut under the carriage (joint(self.carriage.nut,
   self.nut.flange)). Read the heights off the placed parts (aicad measure), never a hand stack.
3. Print the parts that hold them: rod seats, bearing pockets with shoulders, nut traps, the motor plate (the
   nema_motor card), each part's print direction chosen so its holes print upright (designing-for-fdm).
4. Prove it: mech.Slide or a lead-screw mech.Train with turns over the stroke; screw_fits for every screw;
   reach for every screw at the position it is driven from; no_interference where parts meet at rest.
5. Answer each Check item in the docstring; resources/decisions.md has the recipes, numbers.md the sizes.
```

  `resources/decisions.md` (the recipes; each code block is the recipe part in `tests/skills/recipes.py`):

```markdown
# Decisions: building mechanisms

## Guide rods: one fixed, one floating
Two rods held rigidly at both ends bind as soon as they are not exactly parallel. Fix one, float the other:

    self.fixed = Holes(hole.bore(8 * mm, fit="press"), 12 * mm, at=[xyz(x=-26 * mm, y=0 * mm)]).through(self.block.top)
    self.floating = Holes(hole.bore(8 * mm, fit="slide"), 12 * mm, at=[xyz(x=26 * mm, y=0 * mm)]).through(self.block.top)

Clamp the block with an M3 across a slit beside a rod, into a captive nut whose slot drops in from the top:

    self.clamp = Holes(hole.nut_trap(M3, slot="+v", inset=4 * mm), at=[xyz(x=-14 * mm, z=8 * mm)]).through(self.block.front)

## LM8UU retention
A press pocket alone lets the bushing walk out. Two pockets from either end, a lip left between
(`hole.bore(LM8UU, fit="press", shoulder=True)`, the lip midway between rod and outside, typical): the bushing
presses against the lip, the under-seat check holds the lip's thickness. A retaining ring in the groove
(groove_pitch 17.5mm on an LM8UU, MYT) is the other way: the part's groove_a/groove_b ports are its places.

## Lead screws
A lead screw fixed at one end only: the motor's coupler holds it; its free end runs in a loose guide (a slide
bore) or nothing. Fixed at both ends with a rigid nut, it fights the rods (the Duet3D forum's "both ends is a bad
idea"). Float the nut (oversize its screw holes) or use a flexible (helical) or Oldham coupler. Motor above: its
screws are reached from below with the carriage lowered (reach(..., at=slide.to(0 * mm))); motor below: its
body hangs under its plate, which needs a cavity or a raised frame.

## Motor mounts
The plate follows the nema_motor card: the pilot through, the screws counterbored from below
(`hole.clearance(M3, seat="counterbore")`), M3x8 into the motor's 4.5mm threads through an 8mm plate:

    yield screw_fits(M3, 8 * mm, through=self.mount.screws, into=self.motor.screws)
    yield reach(self.mount.screws)

PETG or ABS: a stepper runs at 55 to 75°C (typical), past PLA's softening.

## The stroke
A carriage on rods: `mech.Slide(self.carriage, along="+z", range=(0 * mm, 60 * mm), at=self.travel,
carried=[self.bearings, self.nut], rides=[self.rods, self.screw])` and `yield mech.turns(self, slide)`. Driven by a
lead screw: `mech.Train([(mech.LeadScrewPair(self.screw, self.nut), self.screw, self.nut)], carried=[(self.carriage,
self.nut)], rides=[self.rods])` and `yield mech.turns(self, train, over=60 * mm)`. Both sweep continuously: a
collision between samples is found.

## Designing for tool reach
reach() sweeps the screw's key (DIN 911: its long arm) and a Ø20mm hand from each head: conservative. A blocked
screw names its fix: an access hole through the part in the way, the key's short arm (room=18*mm), a longer key, a
ball-end key (tool=ball_key()). Put screws where a hand reaches them; a screw only reachable with the carriage
moved says so (at=slide.to(...)).

## The load path
A flange nut's flange goes under the carriage, its body up through it: the carriage's weight bears on the flange.
Hung from the flange's screws, it pulls them out of the print (the load-path note).
```

  `resources/numbers.md` (each line cited or typical): NEMA 17 (42.3mm square, 31mm screws, 22mm pilot 2mm proud, 5 x 24mm shaft, the flat 15mm from the tip, 4.5mm across, M3 4.5mm deep: MOONS p. 37, https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf); LM8UU 8 x 15 x 24mm, groove pitch 17.5mm (MYT p. 8, https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0015.pdf); 608 shoulders 10.0mm min, housing 20.0mm max (NSK E126h, https://www.nsk.com/content/dam/nsk/common/catalogs/ctrgPdf/bearings/e126h.pdf); DIN 911 2.5mm key 56/18mm (Böllhoff, https://eshop-cz.boellhoff.com/out/media/pdf/DIN_911_Stahl_10.9___en.pdf); T8 nut Ø22 flange, 15mm, 4 x Ø3.5 on 16mm (typical); coupler Ø19 x 25mm (typical); the hand zone Ø20mm (typical); a ball-end key 25deg (Wera, https://www.tooled-up.com/wera-950spkl-multicoloured-ball-end-hexagon-allen-key-metric/prod/412142/). `resources/sounds-like.md`: a two-column table ("the user says" | "in aicad"): "a focus stage, a Z axis" | "a lead-screw Train, turns over the stroke"; "LM8UU, linear bearings" | "LinearBearing, hole.bore(LM8UU, fit=\"press\", shoulder=True)"; "a stepper, NEMA 17" | "Nema(17), the nema_motor card for its plate"; "every screw reachable" | "reach() on every screw"; "nut traps" | "hole.nut_trap". `example/project.toml` (`[project] process = "fdm"`, `material = "petg"`) and `example/parts/slide.py`: the Stand of `tests/mech/test_lead_screw.py` (base, top plate, two rods, LM8UU, Tr8x2, T8 under the carriage) as one file with `__main_part__ = Stand`, its checks `mech.turns(self, train, over=60*mm)`, `no_interference(self.carriage, self.top)` and `min_wall()` on its printed parts; it passes `aicad test` clean and lists `building-mechanisms` (its bought-in ports' hardware).
- [ ] **Step 4: The other skills' recipes.** `fitting-parts/SKILL.md` "Decide first" gains two rows (117 lines): `| a nut held in the part | a hex pocket, ISO 4032's nut + [fits] nut, the screw's bore through | Holes(hole.nut_trap(M3)), screw_fits(..., into=...) |` and `| a linear bearing (LM8UU) | a press pocket with a lip at its far end | Holes(hole.bore(LM8UU, fit="press", shoulder=True)) |`; its `resources/decisions.md` gains "LM8UU retention" (as above) and "A shaft's axial stack": `STACK = Stack(lower=B608.width, spacer=4 * mm, upper=B608.width)` with the spacer between `B608.shaft_shoulder` (10.0mm, NSK) and `B608.shaft_shoulder_max` (12.2mm, NTN), the housing lip at most `B608.housing_shoulder` (20.0mm). `designing-for-fdm/resources/decisions.md` gains "Nut traps and their print orientation": `hole.nut_trap(M3)` (5.8mm across flats, 2.9mm deep), a top-loaded pocket opening away from the bed needs nothing; one drilled up from the bed face gets its one-layer bridge (roof="bridge"), drilled out after printing; across a horizontal axis its flat faces up (a short bridge); a captive nut its slot (slot="+v", inset=...); its `numbers.md`: "M3 nut pocket 5.8mm across flats (5.5mm ISO 4032 + [fits] nut 0.3mm, BOSL2/NopSCADlib practice, typical)". `housing-electronics/resources/decisions.md` gains "A board above a part that fills the footprint: hang it from the lid": standoffs as posts on the lid, printed lid-down, the board screwed up into them (the L1 after-probe's finding); its SKILL.md stays at 130 lines.
- [ ] **Step 5: `examples/stage`.** A lead-screw focus stage (Decision 35), printed in PETG: `project.toml` (`[project]` `process = "fdm"`, `material = "petg"`), `.gitignore` (`out/\n.aicad/\n`) and four part files. z is up, z = 0 the base plate's top; the rods and the lead screw stand on y = 0.

`parts/frame.py`:

```python
"""The stage's frame (PETG, printed upright on its foot): a 120 x 50 x 8mm foot holding the rods' lower ends (the
left rod pressed, the right one sliding: one fixed, one floating, so they never bind) and the lead screw's free end
in a loose guide (fixed at the motor only), four M3 holes down to the base plate's nut traps, and a 100 x 10 x 200mm
spine at the back carrying the motor plate on two heat-set inserts. The spine stands 30mm behind the axis: the motor
screws' hand zones (reach) clear it."""
from aicad import M3, M3_HEATSET, Box, Holes, Part, hole, min_wall, mm, xyz

ROD_X = 26 * mm
SPINE_Y = 35 * mm  # the spine's centre line: its front face at y = 30
FOOT = [xyz(x=sx * 52 * mm, y=sy * 15 * mm) for sx in (-1, 1) for sy in (-1, 1)]


class Frame(Part):
    def build(self):
        self.foot = Box(120 * mm, 50 * mm, 8 * mm).at(0 * mm, 15 * mm, 0 * mm)
        self.spine = Box(100 * mm, 10 * mm, 200 * mm).at(0 * mm, SPINE_Y, 0 * mm)
        self.fixed_seat = Holes(hole.bore(8 * mm, fit="press"), 6 * mm, at=[xyz(x=-ROD_X, y=0 * mm)]).through(
            self.foot.top)
        self.floating_seat = Holes(hole.bore(8 * mm, fit="slide"), 6 * mm, at=[xyz(x=ROD_X, y=0 * mm)]).through(
            self.foot.top)
        self.guide = Holes(hole.bore(8 * mm, fit="slide"), 5 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.foot.top)
        self.foot_screws = Holes(hole.clearance(M3), at=FOOT).through(self.foot.top)
        self.plate_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=sx * 30 * mm, y=SPINE_Y) for sx in (-1, 1)]
                                   ).through(self.spine.top)

    def checks(self):
        yield min_wall()


__main_part__ = Frame
```

`parts/plate.py`:

```python
"""The motor plate (PETG, printed motor face down): made to the nema_motor card (the pilot through, the four screws
counterbored from below, M3x8 into the motor's 4.5mm threads), the rods' upper ends in slide bores, two M3 down into
the spine's inserts."""
from aicad import M3, Box, Datum, Holes, Part, hole, min_wall, mm, xyz
from aicad.cards import nema_motor
from parts.frame import ROD_X, SPINE_Y

MOTOR = nema_motor.face(17)


class MotorPlate(Part):
    print_direction = (0, 0, -1)

    def build(self):
        self.plate = Box(100 * mm, 62 * mm, 8 * mm).at(0 * mm, 9 * mm, 0 * mm)
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.motor_screws = Holes(hole.clearance(M3, seat="counterbore"),
                                  at=[xyz(x=u, y=v) for u, v in MOTOR.pattern()]).through(self.plate.bottom)
        self.rod_holes = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(x=sx * ROD_X, y=0 * mm) for sx in (-1, 1)]
                               ).through(self.plate.top)
        self.spine_screws = Holes(hole.clearance(M3), at=[xyz(x=sx * 30 * mm, y=SPINE_Y) for sx in (-1, 1)]
                                  ).through(self.plate.top)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 8 * mm), normal="+z")
        self.port("motor_seat", self.seat)
        self.follows(MOTOR, pilot=self.pilot, holes=self.motor_screws)

    def checks(self):
        yield min_wall()


__main_part__ = MotorPlate
```

`parts/carriage.py`:

```python
"""The carriage (PETG, printed upright): four LM8UU, two per rod pressed in from either end against a 4mm lip
(hole.bore(LM8UU, fit="press", shoulder=True): held without clips), the T8 nut's body up through it, its flange
under the carriage so the carriage's weight bears on it (no load-path note), screwed by four M3 into pilots."""
from aicad import M3, Box, Datum, Holes, Part, hole, min_wall, mm, xyz
from aicad.parts import LM8UU, T8
from parts.frame import ROD_X


class Carriage(Part):
    def build(self):
        self.block = Box(72 * mm, 24 * mm, 52 * mm)
        at = [xyz(x=sx * ROD_X, y=0 * mm) for sx in (-1, 1)]
        self.upper = Holes(hole.bore(LM8UU, fit="press", shoulder=True), at=at).through(self.block.top)
        self.lower = Holes(hole.bore(LM8UU, fit="press", shoulder=True), at=at).through(self.block.bottom)
        self.nut_bore = Holes(hole.bore(10 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.block.top)
        self.nut_pilots = Holes(hole.pilot(M3, kind="forming"), 8 * mm, at=[xyz(x=u, y=v) for u, v in T8.pattern()]
                                ).through(self.block.bottom)
        self.underside = Datum.frame(normal="-z")
        self.port("nut", self.underside)

    def checks(self):
        yield min_wall()


__main_part__ = Carriage
```

`parts/stage.py`:

```python
"""A motorised focus stage for a USB microscope, printed in PETG (D1's reference example): a NEMA 17 on a plate at
the top of a spine drives a Tr8x2 lead screw through a helical coupler; the screw's T8 nut, under the carriage,
lifts it on two 8mm rods and four LM8UU over 70mm. Every bought-in part is an aicad.parts part (no size from memory);
the frame screws down to a base plate's nut traps.

building-mechanisms: bought-in (aicad.parts throughout; the coupler and the T8 nut are vendor-typical); guide-rods
(the left rod pressed, the right sliding); bearing-retention (shouldered pockets, under seat 4mm); lead-screw (fixed
at the coupler only, its free end in a loose guide); motor-mount (the nema_motor card, M3x8 into 4.5mm threads,
PETG); stroke (turns over 70mm); reach (the foot, spine and motor screws; the motor's from below, the carriage
lowered: at=slide.to(0)); nut-traps (the base plate's, top-loaded, opening away from the bed); load-path (the nut's
flange under the carriage)."""
from aicad import M3, Assembly, Box, Holes, Length, Part, Pose, hole, joint, mm, no_interference, reach, screw_fits
from aicad.kits import mech
from aicad.parts import Coupler, FlangeNut, LeadScrew, LinearBearing, Nema, Rod
from parts.carriage import Carriage
from parts.frame import FOOT, ROD_X, Frame
from parts.plate import MotorPlate

LOWEST = 16 * mm  # the carriage's underside at travel 0: its nut's flange 4.5mm over the foot
STROKE = 70 * mm


class BasePlate(Part):
    """140 x 80 x 6mm, z -6..0: four M3 nut traps from its top under the frame's foot holes."""

    def build(self):
        self.slab = Box(140 * mm, 80 * mm, 6 * mm).at(0 * mm, 10 * mm, -6 * mm)
        self.traps = Holes(hole.nut_trap(M3), at=FOOT).through(self.slab.top)


class Stage(Assembly):
    travel: Length = 0 * mm

    def build(self):
        self.base = BasePlate()
        self.frame = Frame()
        self.plate = MotorPlate().at(0 * mm, 0 * mm, 200 * mm)
        self.motor = Nema(17, length=40 * mm)
        joint(self.plate.motor_seat, self.motor.face)
        self.coupler = Coupler(5 * mm, 8 * mm)
        joint(self.motor.shaft_tip, self.coupler.seat_a)
        self.screw = LeadScrew("Tr8x2", 175 * mm)
        joint(self.coupler.seat_b, self.screw.top)
        self.rods = Rod(8 * mm, length=206 * mm).at_each([Pose(sx * ROD_X, 0 * mm, 2 * mm) for sx in (-1, 1)])
        z = LOWEST + self.travel
        self.carriage = Carriage().at(0 * mm, 0 * mm, z)
        self.bearings = LinearBearing("LM8UU").at_each(
            [Pose(sx * ROD_X, 0 * mm, z + dz) for sx in (-1, 1) for dz in (0 * mm, 28 * mm)])
        self.nut = FlangeNut("T8")
        joint(self.carriage.nut, self.nut.flange)

    def checks(self):
        lead = mech.LeadScrewPair(self.screw, self.nut)
        train = mech.Train([(lead, self.screw, self.nut)], carried=[(self.carriage, self.nut), (self.bearings, self.nut)],
                           rides=[self.rods])
        yield mech.turns(self, train, over=STROKE)
        slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, STROKE), at=self.travel,
                           carried=[self.bearings, self.nut], rides=[self.rods, self.screw])
        yield screw_fits(M3, 12 * mm, through=self.frame.foot_screws, into=self.base.traps)
        yield screw_fits(M3, 8 * mm, through=self.plate.motor_screws, into=self.motor.screws)
        yield screw_fits(M3, 10 * mm, through=self.nut.holes, into=self.carriage.nut_pilots)
        yield screw_fits(M3, 14 * mm, through=self.plate.spine_screws, into=self.frame.plate_inserts)
        yield reach(self.frame.foot_screws)
        yield reach(self.plate.spine_screws)
        yield reach(self.plate.motor_screws, at=slide.to(0 * mm))
        yield no_interference(self.carriage, self.frame)
        yield no_interference(self.motor, self.plate)


__main_part__ = Stage
```

  The layout, checked while planning against the parts' own extents: the plate's top at 208 (the motor above it to 248, its shaft's tip at 182), the coupler 169 to 194, the screw 6 to 181 (its free end 3mm into the 5mm guide), the rods 2 to 208; the carriage 16 to 68 at travel 0 and 86 to 138 at 70, 31mm under the coupler; the foot screws' hand zones (x ±42 to ±62) clear the carriage (x ±36) and the spine; the motor screws' (r 11.9 from the axis) clear the coupler (r 9.5), the rods and the spine (y ≥ 30). An M3x12 reaches 1.6mm past the trap's nut (the foot 8mm, the nut 2.4mm); an M3x10 engages 6.5mm in the 8mm forming pilots (2·d 6mm). `aicad test examples/stage` passes clean (`tests/test_m2c_examples.py`); if a number above proves off by the parts' built geometry, fix the layout so every check passes and say so in the task report.
- [ ] **Step 6: The README.** A section "Bought-in parts and mechanisms" after "Threads": `aicad catalog lm8uu`, `from aicad.parts import Nema, LinearBearing, LM8UU`, `hole.nut_trap`, `hole.bore(LM8UU, fit="press", shoulder=True)`, `reach`, `mech.Slide`, `mech.LeadScrewPair` and `turns(self, train, over=60*mm)`, in prose and one fenced fragment that compiles (`tests/test_m2c_examples.py::test_every_readme_fragment_compiles`); the examples list (README :137-138 and :829) gains `examples/stage/` and the gearbox's and slide's "Follows" lines gain `building-mechanisms` (their builds now list it).
- [ ] **Step 7: Run the tests:** `uv run pytest tests/skills tests/test_skills.py tests/test_skills_lib.py tests/test_skill_pointers.py tests/test_m2c_examples.py -q` (about 3 minutes: the examples build). Expected: all pass.
- [ ] **Step 8: Commit:**

```bash
git add src/aicad/skills tests/skills tests/test_skills.py tests/skill_blocks.py tests/test_m2c_examples.py examples/stage README.md
git commit -m "D1 Task 9: the building-mechanisms skill and the recipes in fitting-parts, designing-for-fdm and housing-electronics, each built; examples/stage; the README

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 10: The after-probe, the comparison and the close (controller-run)

**Files:**
- Create: `docs/superpowers/practice/d1-probe-after/BRIEF.md`, `docs/superpowers/practice/d1-probe-after/project/` (the session's work), `docs/superpowers/practice/d1-probe-after/project/REPORT.md` (the session's report, then the controller's comparison).
- Modify: the D1 spec (`docs/superpowers/specs/2026-10-10-aicad-d1-design-know-how-design.md`: its status and an `## Outcome` section), `docs/superpowers/roadmap-backcast-cnc-router.md` (a D1 row after G2b's, :908), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §10 (a D1 row after G2a's, :1268; "**Milestone D1: done**" and "**Milestone D1 carry-overs:**" after G2a's carry-overs, :1567-1575).

- [ ] **Step 1: The brief.** Write `BRIEF.md`: the first probe's brief (`docs/superpowers/practice/d1-probe/BRIEF.md`) word for word, its working directory changed to `docs/superpowers/practice/d1-probe-after/project/`. Create `project/project.toml` with `[project]` `process = "fdm"` and `material = "petg"` only (the first probe added `[fdm]` and its own brass and FR4 densities), and an empty `project/parts/`.
- [ ] **Step 2: One session.** Dispatch one fresh agent (model sonnet, as the first probe), with only the brief and the checkout at the D1 head: nothing about the spec, this plan or what changed. Its working directory is the project; it may use the CLI, `aicad help`, the skills, the catalog and the README. Tell it: if writing `REPORT.md` is refused, return the report as text in its final message (the controller saves it, as the first probe's was saved). Keep its tool-call count, its commands and its build times (cold, warm, a `travel` override) for the report. If it ends without a stage that builds, record that; do not rescue it.
- [ ] **Step 3: Compare.** Append to `REPORT.md` a section "Against the first probe":
  - a table of the first probe's 14 stuck points (`docs/superpowers/practice/d1-probe/project/REPORT.md` §2), each marked gone, reduced or remaining, with the evidence (its code, its commands);
  - the new stuck points;
  - spec §9 criterion 4, item by item: any bought-in dimension typed from memory where `aicad.parts` or the catalog has it (its code, the source it cites); whether it uses `hole.nut_trap`, `reach` and a `Slide` or `LeadScrewPair` stroke check; the tool calls against about 90; the stuck points against 14; its checks against the first probe's 153;
  - the first probe's failed commands (§3) that recur.

  No scoring.
- [ ] **Step 4: Close.**
  - The D1 spec: `**Status:** done (<date>, branch d1)` and an `## Outcome` section: each §9 criterion with its test or evidence (the table below), the after-probe's result, the decisions made while building (from the task reports and this plan's Decisions, Decision 22's reversed reach criterion among them), and the carry-overs (what the probe and the review left).
  - The roadmap, after G2b's row: `| **D1** Design know-how for printed mechanisms | **done (<date>).** Shipped: aicad.parts (sourced NEMA 14/17/23, couplers, Tr8 lead screws and T8 nuts, rods, LM..UU, SK/SC, MGN, ball bearings with shoulders, KFL08/KP08), the catalog finding them, hole.nut_trap and [fits] nut, screw_fits into a nut, hole.bore(shoulder=), reach() (DIN 911 keys, screwdrivers, fingers), mech.Slide and mech.LeadScrewPair swept continuously, Rack.for_stroke, the load-path note, aicad help addressing/api/materials, the building-mechanisms skill, examples/stage | the **microscope focus stage** again: <calls> tool calls against about 90, <n> stuck points against 14 | G2a | M | new (2026-10-10) |`.
  - Main spec §10: a row after G2a's, `| **D1 Design know-how** | docs/superpowers/specs/2026-10-10-aicad-d1-design-know-how-design.md: aicad.parts (bought-in parts as sourced, modelled parts), hole.nut_trap, hole.bore(shoulder=), screw_fits into a nut, reach(), mech.Slide and mech.LeadScrewPair in Train and turns, aicad help addressing/api/materials, the building-mechanisms skill, examples/stage | an agent designs a printed lead-screw stage with no bought-in size from memory, proving its stroke and every screw's reach. **Done** (<date>; "Milestone D1: done", below) |`; a "**Milestone D1: done**" paragraph after G2a's carry-overs, in G2a's form (what shipped as bullets, then the after-probe in one paragraph); and "**Milestone D1 carry-overs:**".
- [ ] **Step 5: Review and the suite.**
  - The final whole-branch review (opus) against the spec and this plan; each fix committed.
  - Then one full suite, the only one in this milestone: `uv run pytest -q` (about 20 minutes, a little longer by this milestone's tests); expect all to pass. Sweep any stray python processes of your own afterwards (`pgrep -fl python`).
- [ ] **Step 6: Commit:**

```bash
git add docs/superpowers/practice/d1-probe-after/ docs/superpowers/specs/2026-10-10-aicad-d1-design-know-how-design.md \
  docs/superpowers/roadmap-backcast-cnc-router.md docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "D1 close: the probe after (report against the first probe), spec outcome, roadmap (D1 done) and Milestone D1: done

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

## Success criteria → their tests or evidence

| Spec §9 | Where |
|---|---|
| 1. NEMA 17: 42.3, 31, Ø22 x 2, a 5 x 24 shaft with a 15 x 4.5 flat, M3 4.5 deep | Task 1 `tests/parts/test_data.py::test_nema_17_is_the_drawings`; Task 2 `tests/parts/test_bodies.py::test_the_nema_17_has_the_drawings_extent`, `::test_the_flat_is_the_last_15mm_and_4_5_across`; Task 3 `tests/cards/test_nema_motor.py::test_the_shaft_fields_are_the_shared_data` |
| 1. LM8UU: 8 x 15 x 24, groove pitch 17.5 | Task 1 `tests/parts/test_data.py::test_lm8uu` |
| 1. The 608 shoulder minimum of 10.0 | Task 1 `tests/parts/test_data.py::test_the_608_shoulders` |
| 1. DIN 911 2.5mm key: 56/18 | Task 1 `tests/parts/test_data.py::test_din_911_keys`; Task 6 `tests/reach/test_tools.py::test_an_m3_socket_head_takes_the_2_5mm_key` |
| 1. The M3 nut trap pocket: 5.5 + 0.3 | Task 4 `tests/holes/test_nut_trap.py::test_the_m3_pocket_is_5_5_plus_0_3`, `::test_the_pocket_is_a_hex_flats_on_v_from_the_top` |
| 2. A nut-trap screw passes and fails `screw_fits` | Task 4 `tests/holes/test_nut_trap.py::test_a_screw_through_the_nut_passes_and_one_short_fails`, `::test_a_trap_drilled_from_the_far_side_holds_the_nut_at_its_floor` |
| 2. `reach` on the D1 probe's motor screw at the carriage's two positions | Task 7 `tests/reach/test_probe.py` (Decision 22: passes lowered, fails raised, as the probe found) |
| 2. A lead-screw slide passes `turns` over its stroke and fails when too long | Task 7 `tests/mech/test_lead_screw.py::test_a_lead_screw_slide_passes_over_its_stroke`, `::test_a_stroke_too_long_fails_naming_the_position`, `::test_a_collision_between_two_samples_is_found` |
| 2. An LM8UU press pocket with a shoulder builds and holds its wall check | Task 5 `tests/holes/test_bearing_bore.py::test_an_lm8uu_pocket_with_a_shoulder_holds_its_wall_check` |
| 3. `aicad catalog lm8uu` finds the part | Task 1 `tests/parts/test_catalog.py::test_aicad_catalog_lm8uu_says_how_to_place_it` |
| 3. `help addressing`, `help api`, `help materials` exist | Task 8 `tests/test_d1_discovery.py::test_aicad_help_prints_the_page`, `::test_the_mcp_serves_the_same_pages`; `tests/addressing/test_help.py` |
| 3. The teardrop message names `teardrop=False` | Task 8 `tests/holes/test_teardrop_fix.py::test_the_teardrops_failure_names_teardrop_false` |
| 4. The after-probe | Task 10 `d1-probe-after/project/REPORT.md` |

## Self-review

- **Spec coverage.**
  - §1 `aicad.parts` (Parts with `process = "none"`, a material, bodies, ports, sources; `Nema` 14/17/23 with body-length families, flange, pilot, the 5 x 24 shaft with its 15mm flat, M3 4.5 deep, the connector side, ports `face`/`shaft`/`shaft_tip`; the card reading the same data; `Coupler` with set screws as ports; `LeadScrew` and `FlangeNut` (typical, `flange` port, a hole pattern); `Rod`, `LinearBearing` with groove positions, `ShaftSupport`, `BearingBlock`, `Rail`, `Carriage`; `BallBearing` with shoulders and F versions; `PillowBlock` with the vendors' range; catalog discovery and "your own:" per kind; brass and fr4): Tasks 1, 2, 3.
  - §2 `hole.nut_trap` (ISO 4032 + `[fits] nut` 0.3, flats-up, depth nut + 0.5, `slot=`, `roof="bridge"`/None, the clearance bore), `hole.bore(LinearBearing | BallBearing, fit=, shoulder=)`, `screw_fits(..., into=<nut trap>)`: Tasks 4, 5.
  - §3 `reach` (the DIN 911 key, `room` default l1, the Ø20 hand zone, PH1/PH2 by size, the thumb screw's finger zone, `ball_key(angle=25*deg)`, the failure's screw, part, point and faces, and fix, `at=`, sourcing and conservatism): Tasks 6, 7, 9 (the help says it is conservative: `aicad.reach`'s docstring and the skill).
  - §4 `mech.Slide`, `mech.LeadScrewPair`, `Train(..., carried=)`, `turns(self, slide_or_train, over=)` with both ends and anywhere along the stroke, `Rack.for_stroke`, the load-path note: Task 7.
  - §5 `help addressing` (split faces, `xyz` on a face and on patterns, `at_each` with `Pose`, `through(datum)`, ports and namespaces, `screw_fits` pairing; built snippets; refusals ending "(aicad help addressing)"), `Holes.through(<datum>)`, the teardrop message, the NEMA card's teardrop, `card-available`, `--no-skills`, `help api`, `help materials`: Tasks 3, 8.
  - §6 skills (guide rods, LM8UU retention, rod clamping, lead screws, motor mounts, a board above a full footprint, a shaft's axial stack, nut traps, tool reach; the new building-mechanisms skill), each built: Task 9.
  - §7 codes: `bad-part` (Task 1), `tool-blocked` (Task 6); `load-path` (Task 7, an info: Decision 28).
  - §8 out of scope: nothing here builds bevels, pulleys, extrusions, latches, physics, a core slide joint or board hole patterns.
  - §9: the table above; §9.4 by Task 10.
- **Placeholders.** Code, messages, signatures and test values are given. What only a run can tell is named with its rule: face roles of a fused nut-trap tool (Task 4 Step 7: pinned by its tests), a datum-drilled hole's start off the body (Task 8 Step 4), the examples' exact layout numbers within the stated clearances (Task 9 Step 5: `aicad test` clean is the bar), the after-probe (Task 10).
- **Type consistency.** The same in every task: `PartError`, `nema`, `coupler`, `lead_screw`, `flange_nut`, `rod`, `linear_bearing`, `shaft_support`, `bearing_block`, `rail`, `carriage`, `ball_bearing`, `pillow_block`, `hex_key`, `key_for`, `screwdriver` (data); the spec classes and their fields (`NemaSpec.shaft_length/flat_length/flat/tapped/flange_hole/screw/connector/lengths`, `LinearBearingSpec.bore/od/length/groove_pitch/groove_w/groove_d/width/grooves()`, `BallBearingSpec.shaft_shoulder/housing_shoulder/shaft_shoulder_shielded/housing_shoulder_shielded/shaft_shoulder_max/flange_d/flange_w`, `FlangeNutSpec.thread_d/flange_d/flange_t/length/body_d/hole_d/pcd/holes/pattern()`, `LeadScrewSpec.d/pitch/starts/lead/thread`, `HexKey.s/e/l1/l2`, `Screwdriver.tip/shaft_d/blade/handle_d`, `HAND_D`, `HAND_L`, `FINGERS`); `all_items`; the Part classes and their ports (`Nema.face/shaft/shaft_tip/screws`, `Coupler.end_a/end_b/seat_a/seat_b/set_a/set_b`, `LeadScrew.bottom/top`, `FlangeNut.flange/screws` and its `holes` feature, `LinearBearing.bottom/top/groove_a/groove_b`); `MOONS_17`, `SHAFT_L_17` ... `FLAT_23`, `NemaFace.shaft_length/flat_length/flat`, `Measure.round_wall`; `Profile.nut_allowance`; `hole.nut_trap(screw, depth, slot, roof, inset, fit)`, `HoleSpec.slot/roof/inset`, roles `pocket`/`slot`, `nut_trap_tool`, `nut_geometry`, `_nut_fits`; `hole.bore(..., shoulder=)`; `Shift`, `Moved`, `Reach`; `aicad.reach` (`Piece`, `KeyTool`, `DriverTool`, `FingerTool`, `hex_key`, `ball_key`, `screwdriver`, `thumb_screw`, `tool_for`, `envelope`, `tool_text`, `head_top`, `reach`); `measure_reach`; `Slide(part, along, range, at, carried, rides)` (`.vector/.lo/.hi/.at/.moving/.stroke/.shift()/.label()/.to()`), `LeadScrewPair(screw, nut)` (`.lead/.hand/.travel()`), `Train(..., rides=)`, `.driver()`, `.along()`, kind `"lift"`, `RigidSweep(between=, ts=, stroke=)`, `REFINE`, `STROKE_STEPS`, `Rack.for_stroke`; `load-path`; `help_pages.ADDRESSING`, `SNIPPETS`, `addressing_text`, `api_text`, `materials_text`, `ADDRESSING_URI`, `API_URI`, `MATERIALS_URI`; codes `bad-part`, `tool-blocked`, `load-path`.
