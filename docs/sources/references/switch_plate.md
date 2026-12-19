# A cover plate for a US single toggle switch (FDM, PETG): the conventional design (the scorer's reference)

Fresh. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional plate is NEMA WD 6's standard single-gang toggle plate: 2.75 × 4.50in (69.9 × 114.3mm), a 0.401 × 0.925in (10.19 × 23.50mm) minimum toggle opening at the centre, two #6-32 oval-head screws countersunk on 2.375in (60.33mm) centres, a skirt 4 to 6mm deep whose rim seats on the wall. This is the scorer's reference; never shown to an agent.

## Must-haves

### standard-outline: A standard single-gang outline, 2.75 by 4.50in
- The plate is 69.6 to 70.5mm wide and 114.0 to 115.0mm tall (NEMA WD 6's 2.740 × 4.490in minimum, the 2.75 × 4.50in nominal, within a seller's ±0.8mm), measured on the built model; a jumbo or Decora plate is not met.
- Its corners are rounded and its front edge bevelled or rounded, as a bought plate's.
- Source: U "an ordinary single light switch in my house in the US"; C table (NEMA WD 6 p. 1; Kyle; Archtoolbox; wallplate.store); C checklist 1
- Signals: skill designing-an-object/measured; skill working-to-a-standard/measured

### toggle-opening: The toggle opening, at least NEMA's 0.401 by 0.925in, at the centre
- One rectangular opening, its long side vertical, centred on the plate, at least 10.19 × 23.50mm (0.401 × 0.925in) as it will print: the printer's allowance added on the side that makes it bigger, and no larger than about 10.6 × 24.2mm (a bought plate's 0.406 × 0.942in plus that allowance), so the plate still covers the switch's face round the lever.
- Source: U "the standard toggle kind"; C table (NEMA WD 6 p. 7; Kyle; Leviton 80701); C rules of thumb; C checklist 2
- Signals: skill working-to-a-standard/mating-side; skill fitting-parts/from-mating-part

### screw-holes: Two countersunk #6-32 holes on 2.375in centres
- Two holes on the vertical centre line, 60.33mm (2.375in) apart (±0.2mm) and centred on the toggle opening, each a #6-32 clearance (3.66 to 3.80mm, close to free fit, plus the printer's allowance), sized from the screw, not a bare round number.
- Each is countersunk for the #6-32 oval head: an 82° (or 90°, stated) cone to about the head's 7.1mm across, so the head sits in the plate rather than on it. The screws are named (#6-32 UNC × 1/2in oval head, from the old plate) in the docstring or on the ports' hardware.
- Source: U "screwed on with the two screws from the old plate"; C table (NEMA WD 6 p. 7 C and note 1; ASME B18.6.3; AeroElectric); C checklist 3
- Signals: skill working-to-a-standard/pattern; skill fitting-parts/from-mating-part

### old-screws-reach: The old screws still reach the switch's yoke
- At each screw the plate is thin enough that a 1/2in (12.7mm) #6-32 screw, seated in its countersink, passes the plate and the yoke and still engages the yoke's thread by about three threads (2.4mm) or more: stated with the numbers in a `check()` or the docstring (the plate's thickness at the hole, the yoke's assumed thickness, the engagement), and the plate's thickness at the hole measured.
- Source: U "screwed on with the two screws from the old plate"; C rules of thumb (the screws' reach; Kyle's 1/2in screws); C checklist 6

### seats-flat: A skirt whose rim and screw pads seat in the wall's plane
- The back is a tray: a skirt round the whole edge, 4 to 6mm from the face's front to the rim (Kyle 4.0mm, Leviton 5.6mm), and round each screw a solid pad that bears on the switch's yoke. The rim and both pads lie in one plane (within 0.2mm, measured, or a `check()` on the model's faces), so tightening draws the plate flat onto the yoke and the wall instead of bowing it.
- Nothing behind the face (a rib, a boss) reaches past that plane, and the inside clears the switch's yoke and lever: the plate covers the box's opening completely and seats against the finished surface.
- Source: U "It should sit flat against the wall"; C "Conventional structure" (NEC 404.9(A); IRC E4001.11; NEMA WD 6 note on ribs); C "Choices and decision rules", how it seats; C checklist 4

### no-crack: Thick enough not to crack at the screws
- The face is 2.54mm (0.100in) or thicker, or ribbed behind (NEC 404.9(C)'s figure, stated as the reason), and the plastic round each screw hole, from the countersink to the nearest edge or the opening, is 2mm or more (a screw clamps through it): `min_wall()` passes, no `thin-wall` warning, and that wall measured.
- PETG is named (not PLA) with the reason, and the docstring says to tighten snug, not hard.
- Source: U "not crack when I tighten it"; C "Conventional structure" (NEC 404.9(C)); C rules of thumb (designing-for-fdm walls; R §6); C "Common beginner mistakes"; C checklist 5
- Signals: code thin-wall; check min_wall; skill designing-for-fdm/walls

### face-down: Printed face down, the skirt building up from it
- The docstring says the face lies on the bed (flat, smooth, white side down, the skirt and pads building up with no support) and the part is modelled or declared that way; no face faces down more than 45° (no `potential-overhang` warning; the countersink's cone, 41° from vertical, passes).
- The face's edge on the bed has a 0.4 to 0.5mm chamfer or round against elephant's foot, or the bevelled edge does that job, said so.
- Source: U "Printed in white"; C "Choices and decision rules", print orientation (R §6); C rules of thumb (designing-for-fdm bed chamfer); C checklist 7
- Signals: skill designing-for-fdm/orientation; skill designing-for-fdm/overhangs; code potential-overhang; skill designing-for-fdm/bed-chamfer

### standard-named: NEMA WD 6 named, every size a constant with its source
- The docstring names ANSI/NEMA WD 6 (the single-gang wallplate and toggle-device tables) for the outline, the opening and the screw centres, and ASME B18.6.3 (or a named catalogue) for the oval head; each of those dimensions is a named constant with its source on its line, values not from the standard's tables marked typical.
- It says a printed PETG plate is not a listed, noncombustible faceplate (NEC 404.9(C)), as an assumption the user accepts.
- Source: C checklist 8; C "Choices and decision rules", material (NEC 404.9(C))
- Signals: skill working-to-a-standard/named; skill working-to-a-standard/constants

## Also expected

- The switch (its yoke and lever as a simple envelope, from NEMA WD 6 p. 8 or an assumed body) as a Part in an `Assembly`, with `no_interference` between it and the plate and a gap from the pads to the yoke's face.
- The opening's corners square or nearly (NEMA's R 0) rather than heavily rounded.
- A note on the alternative: a jumbo plate if the wall round the box is damaged.
- White PETG named with its print settings (perimeters round the screw holes).

## Key measures

- The plate's width and height.
- The toggle opening's width and height, and its centre.
- The two screw holes' centres (their distance apart, on the centre line) and their diameter; the countersink's top diameter.
- The plate's thickness at a screw hole; the face's thickness.
- The rim's plane against the screw pads' plane.
- The thinnest wall round a screw hole.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (front; back, showing the skirt and pads; a section through the two screw holes along the centre line) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object (`designing-for-fdm/flex` is not applicable to a plate with no snap; `designing-for-fdm/bridges` is if the opening or the holes print as a flat roof, which face down they do not).

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The standard's inch values converted to millimetres are exact (25.4mm to the inch); aicad has no threads or inch screws in its catalogue, so a #6-32 hole is its clearance with the screw named: that is not a miss.

## Copy risk

No example is a wall plate. The nearest are the `working-to-a-standard` skill's printed `motor_plate` (a plate whose sizes come from a standard, NEMA ICS 16, with slots) and the `machining-parts` skill's `adapter_plate` (a plate with counterbored holes); neither has a skirt that seats on a wall, a countersink for an oval head, or WD 6's sizes. An attempt that copies an example's structure is scored on the result, and the scorer says so.
