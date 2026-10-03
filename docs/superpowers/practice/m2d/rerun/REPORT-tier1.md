# M2d re-run, tier 1: wall_hook, cable_clip, hex_organizer, gridfinity_bin, knob

*(Saved by the controller: the practice agent's write was refused by the harness, so it returned the text; condensed in layout. Paths are under `docs/superpowers/practice/m2d/rerun/`; commands run as `uv run aicad <cmd> parts/<slug>.py --root docs/superpowers/practice/m2d/rerun/<slug>`.)*

All five build with no error and no `deprecated` diagnostic; `aicad test` passes on each.

---

# Wall hook (wall_hook): fdm, PETG

- **Builds:** yes. **Checks:** 11/11 (`min_wall()`; loop gap, lip rise, countersink width, plate under each countersink, holes under the round-top limit, both screws clear of the root fillets, driver clearance over the lip, upper screw under the plate's top, screw spacing). **Warnings:** none. **Cycles:** 3 (an inside arc the long way, `ccw=False`; a profile left without `.on()`, found by `bbox`; the loop gap 17 → 21mm).
- **Skills listed:** designing-an-object, designing-for-fdm, fitting-parts, mounting-and-bracing.
- **Matches the conventional design:** yes (a back plate with two countersunk holes, a curved arm with a lip, printed on its side). One departure: the upper screw's height.
- **Design:** one part; plate 5mm × 60 × 20mm; arm 6mm, a 14mm seat, a quarter circle (radii 13/7) into a lip 7mm above the curve; 3mm root fillets; two M4 countersunk wood screws, one below the arm (z 8), one above (z 50), each `clearance(M4)` 4.8mm with a 1.6mm 45° chamfer (8.0mm across a 7mm head). Printed on its side (`print_direction [0,1,0]`). Options: a J on its side (chosen); a straight peg standing (root across the layers); the J standing (same). Departure: the top screw is 28mm above the seat (not within 15mm of the arm's top) so a driver clears the lip; a check states it.
- **Check items:** designing-an-object all hold (loads: `seat` down, `back` up; no load warning); designing-for-fdm `orientation`, `layers`, `bed-face`, `overhangs`, `round-tops` (4.8mm holes), `walls`, `corners` (3mm fillets), `bed-chamfer` hold, the rest not applicable; fitting-parts `from-mating-part` holds, the rest not applicable; mounting-and-bracing `load-stated`, `arm-under-shelf` (the seat, nothing on it), `wall-fixing` (with the departure), `print-orientation` hold, the bracket and shelf items not applicable.
- **Measurements:** loop gap `distance(...front_high, ...lip_inside)` 21mm; `bbox(wall_hook)` 32 × 20 × 60mm; holes 4.8mm at z 8 and 50; 12.97g.
- **Friction:** `arc_to(center=)`'s default direction undocumented; a profile with no `.on()` fails only as a chamfer error; a hook's top-screw rule; a filleted face's centre.

---

# Cable clip for a desk edge (cable_clip): fdm, PETG

- **Builds:** yes. **Checks:** 13/13 (`min_wall()`; grip interference 0.2–1mm; jaw reach, thickness, root fillet, root strain, taper; channel ≥ cable; slot < cable; slot ≥ 3mm; channel-arm strain; arm taper and walls; arm root fillet). **Warnings:** none. **Cycles:** 13 (a port/param name clash; a cut facing the wrong way; a bed chamfer that failed on a ring with the slot through it, fixed by cutting the slot after the chamfer and chamfering its flanks separately; strain checks rewritten as ratios).
- **Skills listed:** designing-an-object, designing-for-fdm, mounting-and-bracing.
- **Matches the conventional design:** yes. A C clamp for the desk thickness (assumed 25mm) and a round channel with a snap-in slot narrower than the cable.
- **Design:** one part on its side; spine 5mm; jaws reach 20mm under the desk, parallel grip faces 24.5mm apart (0.5mm of grip), tapering 4 → 2.5mm, 2mm root fillets, lead-in rounds; channel hole `fit(5mm, "clearance")` 5.3mm, slot 4.2mm away from the desk, arms tapering 2.4 → 1.6mm with 1.25mm fillets; strain checks with an assumed PETG allowance of 2%. Ports `desk_top` up, `cable_seat` down. Options: the C with a snap channel on its side (chosen); an adhesive cradle; the C standing (jaws across the layers).
- **Check items:** designing-an-object all hold; designing-for-fdm `orientation`, `layers`, `bed-face`, `overhangs`, `round-tops` (the hole's axis along the print direction), `walls`, `corners`, `flex` (taper, root fillets, strain checks), `bed-chamfer` hold; mounting-and-bracing `load-stated`, `print-orientation` hold, the rest not applicable.
- **Measurements:** jaw gap 24.5mm; channel 5.3mm; slot 4.2mm; jaw reach 20.3mm; 32.6 × 16 × 32.5mm; 6.5g.
- **Friction:** `feature-failed chamfer` names no edge; `**` and areas on lengths; no PETG strain allowance in numbers.md; cutting from a profile on a datum.

---

# Hex-key organizer (hex_organizer): fdm, PLA

- **Builds:** yes. **Checks:** 7/7 (`min_wall()`; hole = key + 0.2–0.5mm; floor ≥ 2mm; wall between holes; shallowest ≥ 15mm; depth ≥ half the height; entry chamfer leaves a flat). **Warnings:** none. **Cycles:** 1.
- **Skills listed:** designing-an-object, designing-for-fdm.
- **Matches the conventional design:** **partially (agent's own score).** Holes sized to each tool, depth stepped by size, chamfered entries: yes. Labels: no; aicad has no text or engraving, so the label is the stair (one step per size) and the sizes are in the docstring.
- **Design:** eight hexagonal holes for 1.5–8mm keys, each `fit(key, "clearance")` across the flats, 3mm apart; a stepped block rising 3mm per key from 20 to 41mm; each hole a pocket stopping 3mm above the bed; 0.6mm entry chamfers; 0.5mm bed chamfer.
- **Check items:** designing-an-object all hold; designing-for-fdm `orientation`, `bed-face`, `overhangs`, `walls` (3mm between holes), `hollow` (pockets, not a Shell), `bed-chamfer` hold, the rest not applicable.
- **Measurements:** 67.4 × 21.6 × 41mm; holes 1.8, 4.3, 8.3mm across the flats; depths 17 to 38mm; 51.4g.
- **Friction:** no text or engraving (the language); different-sized holes need `self.add(...)`.

---

# Gridfinity bin, 1×2×3u (gridfinity_bin): fdm, PLA

- **Builds:** yes. **Checks:** 8/8 (`min_wall()`; foot steps at 45°; foot 4.75mm; lip 4.4mm; solid floor; lip top width; wall; opening ≥ 30mm). **Warnings:** one `potential-overhang` allowed on `self.body` only (its underside between the feet, an 8mm bridge, the standard's own). **Cycles:** 1.
- **Skills listed:** designing-an-object, designing-for-fdm (working-to-a-standard read by name).
- **Matches the conventional design:** **partially (agent's own score).** The foot is the published profile and measures as the README's (1266.81mm² at the bottom), on a 42mm grid, with a stacking lip; but the lip's horizontal placement and underside are not in the skill's numbers, so the agent derived them (inset 2.15mm, a 45° wedge under it), marked typical.
- **Design:** constants with sources (grid 42, unit 7, gap 0.5, radius 3.75, foot 0.8/1.8/2.15, lip 0.7/1.8/1.9); body 41.5 × 83.5mm; two feet, each a ruled `Loft` of four rounded sections, on the 42mm pitch; wall top at 21mm, the lip above to 25.4mm; wall 1.2mm; the cavity one ruled `Loft` cut from a solid floor 6mm above the bed.
- **Check items:** designing-an-object all hold; designing-for-fdm `orientation`, `bed-face`, `overhangs` (one narrow allow), `bridges`, `walls`, `hollow`, `bed-chamfer` (the foot's 0.8mm step), `standard` (except the derived lip) hold, the rest not applicable; working-to-a-standard `named`, `constants`, `every-dimension` (except the lip), `mating-side`, `pattern` (feet at y ±21), `measured` hold, `type` and `thin-feature` not applicable.
- **Measurements:** 41.5 × 83.5 × 25.4mm; foot 4.75mm high, bottom area 1266.81mm²; cavity from z 6mm, 39.1 × 81.1mm; 32.1g.
- **Friction:** the lip's insets and top width are not in numbers.md; whether a printable lip underside is a departure; only a single-foot example.

---

# Knob with a D-shaft bore (knob): fdm, PLA

- **Builds:** yes. **Checks:** 7/7 (`min_wall()`; press fit on both bore sizes; bore blind; wall round the bore; bridge span; pointer clear of the round; ribs wide and clear). **Warnings:** one `potential-overhang` allowed on `knob.bore` only (its flat roof, a 6.25mm bridge). **Cycles:** 1.
- **Skills listed:** designing-an-object, designing-for-fdm (working-to-a-standard read by name).
- **Matches the conventional design:** yes (a revolved body, ribs, a D bore at the shaft size with a press fit, a pointer mark).
- **Design:** a `Revolve` on `Datum.axial("+z")`; barrel radius 19mm, 22mm tall, top edge rounded 3mm (`arc_to(center=)`); 24 ribs 1.2mm wide, 1mm proud (40mm across the ribs); a D bore `d_shape(fit(6.35mm, "press"), fit(5.8mm, "press"))` (6.25mm, flat 5.7mm) 14mm up from the base; a 9 × 1.5 × 0.8mm pointer groove; a 0.5mm base chamfer. Options: base down with an allowed bore-roof bridge (chosen, as `examples/knob`); face down (the groove would bridge, the round would curl); a grub-screw clamp.
- **Check items:** designing-an-object all hold; designing-for-fdm `orientation`, `layers`, `bed-face`, `overhangs` (one narrow allow), `bridges` (6.25mm < 10mm, checked), `walls`, `bed-chamfer`, `standard` hold, the rest not applicable; working-to-a-standard `named`, `constants`, `every-dimension`, `mating-side`, `measured` hold, the rest not applicable.
- **Measurements:** 40 × 40 × 22mm; bore 14mm deep, 6.25mm, flat 5.7mm; pointer 9 × 1.5 × 0.8mm; 30.8g.
- **Friction:** whether the press allowance applies to the flat too; whether `examples/knob`'s radius is the barrel or the overall.

## Renders

`docs/superpowers/practice/m2d/rerun/<slug>/out/` (iso, front, and sections for each).
