# A printed bracket holding a NEMA 17 stepper at the end of a 2020 extrusion (fdm, PETG): the conventional design (the scorer's reference)

M2e. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional bracket is a PETG L (or end cap) with webs: a plate the NEMA 17's face screws to through its 22mm pilot and its 31mm square of M3s, the shaft through it and across the rail, the GT2 pulley on the far side close to the face, the belt running from it along the rail; a foot fixed to the 2020's end with M5s (into the tapped end, into T-nuts in a slot, or both); the belt's pull carried in the plane of the plates or by gussets in it, printed so that plane lies on the bed; and a take-up for the belt, by screws. This is the scorer's reference; never shown to an agent.

## Must-haves

### assembly: An Assembly of the bracket, with the motor and the extrusion as context parts
- An `Assembly` places the printed bracket (its own `Part`, process "fdm", material PETG), a NEMA 17 motor (a `Part` with process "none": its 42mm square body, its 22.0mm pilot boss 2.0mm proud and its 5mm shaft about 23mm long) and a length of 2020 extrusion (a `Part`, process "none", aluminium), each placed where it mates: the motor's face on the bracket's plate, its pilot in the pilot hole; the bracket on the extrusion's end or side face. A GT2 pulley may be a context part too.
- `no_interference` holds between the bracket and the motor, and between the bracket and the extrusion (or the build shows each pair only touching).
- Source: U "a printed bracket to hold a NEMA 17 stepper motor at the end of a 2020 aluminium extrusion"; C "Conventional structure"; C checklist 1
- Signals: skill designing-an-object/pieces

### drive-across: The shaft across the rail, so the belt runs along it
- The motor's shaft axis is perpendicular to the extrusion's long axis (90° ± 0.25°, measured on the assembly), so the pulley turns in a plane containing the rail's direction and a belt span from it runs parallel to the rail (Gates' 1/4° alignment).
- The belt's line is stated: which span goes to the carriage, its height or offset from the rail (assumed to match the carriage's clamp and the idler), and the spans clear the extrusion, the bracket and its screw heads by 1mm or more (measured from the pulley's pitch circle, 12.73mm across, or its 16mm flanges, to the nearest face).
- Source: U "so a GT2 pulley on the motor can drive a belt running along the rail"; C "Conventional structure"; C "Choices and decision rules", the shaft's direction and the belt's line; C checklist 2

### nema-face: The NEMA 17 face to its standard
- The docstring names the standard (NEMA ICS 16, frame 17, or the motor's datasheet) and each dimension it takes is a named constant with its source.
- A pilot hole for the 22.0mm boss, 22.1 to 22.6mm across, through the plate or at least 2.0mm deep, so the face seats flat; four M3 clearance holes (3.2 to 3.6mm, ISO 273) on a 31.0mm square centred on the pilot (one hole's centre measured, within 0.1mm of 15.5mm from the pilot's centre in each direction); the plate's face under the motor at least the 31mm square plus the screw heads, flat.
- Source: U "a NEMA 17 stepper motor"; C "Typical sizes" (pilot, screws); C "Choices and decision rules", the pilot hole; C checklist 3
- Signals: skill working-to-a-standard/pattern; skill working-to-a-standard/every-dimension; skill working-to-a-standard/mating-side; skill designing-for-fdm/standard

### motor-screws: Four M3 screws that reach the motor's threads and not their bottom
- The four motor screws are named (M3, head type and length) on the motor holes' port, and each engages 3 to 4.5mm of the motor's thread: the screw's length less the plate's thickness under its head is at least 3mm and no more than the 4.5mm thread depth (a 5mm plate takes M3 × 8, a 6mm plate M3 × 10), in a `check()` or the docstring with the numbers.
- Source: C "Choices and decision rules", the motor's screws (Handson's 4.5mm depth; Pololu's M3 × 6 through 3mm); C rules of thumb (motor screws); C checklist 4
- Signals: skill fitting-parts/from-mating-part

### extrusion-fixing: Fixed to the 2020 with M5s, short of the slot's floor, and kept from turning
- The bracket fixes to the extrusion with M5 screws through clearance holes (5.3 to 5.8mm, ISO 273, from the catalog's clearance): an M5 into the end's tapped 4.2mm centre hole, engaging about 8mm and no deeper than the tap (10mm, or the depth stated), and/or at least two M5s into T-nuts in one or more slots, each screw's length the foot's thickness plus no more than about 6mm (the slot's depth) and at least about 4mm (through the nut). Each screw and nut is named (size, length, T-nut type).
- The bracket cannot turn about a single screw: two or more fixings, or one and a key or lip in a slot or round the profile.
- The docstring says whether the extrusion's end is tapped M5 (given or assumed) and how the belt's load reaches the extrusion (in bearing on its end face, or by the clamped T-nuts).
- Source: U "at the end of a 2020 aluminium extrusion"; C "Typical sizes" (2020 slot, centre hole, tee nut); C "Choices and decision rules", fixing to the 2020; C checklist 5
- Signals: skill fitting-parts/from-mating-part

### pulley-room: The shaft long enough for the pulley, the pulley clear and close to the face
- The pulley (a GT2 20-tooth, 5mm bore, about 16mm across its flanges and 16mm long, assumed and named) fits on the shaft beyond the plate: the shaft's length from the motor's face (23mm, or the motor's stated length) less the plate's thickness at the shaft and a gap of about 1mm holds the pulley's length, so both set screws land on the shaft (the plate at the shaft about 6mm or less, or counterbored on the pulley's side), in a `check()` or the docstring with the numbers.
- The pulley's flanges clear the bracket and the extrusion by about 1mm or more all round (a `gap()` or a measure on the assembly), its set screws can be reached with a key, and the belt can be put on without taking the bracket off.
- The pulley's belt line is within about 15mm of the motor's face (the motor's bearings: 28N at 20mm), stated.
- Source: U "so a GT2 pulley on the motor can drive a belt"; C "Typical sizes" (shaft, pulley, shaft limits); C "Choices and decision rules", the motor's bearings, the plate's thickness at the motor, the pulley's room; C checklist 6

### belt-load: The belt's pull stated, and carried without flexing
- The docstring states the belt's load: the two spans' tension (about 27 to 36N each, Gates' 6 to 8 lbf for a 6mm GT2, or another value with its source), so about 55 to 75N on the pulley, along the rail towards its far end; a port on the bracket where that load arrives (the motor's face, or the pulley side) states it as `load=`, and there is no `load-unsupported` warning.
- The load path is arranged against bending: the belt's pull runs in the plane of the bracket's plates, or webs (gussets, ribs) in that plane join the motor plate to the foot on the extrusion; plates and webs are about 4mm thick or more; inside corners on that path are filleted (1mm or more).
- The docstring or a `check()` works out the bracket's deflection at the belt line under that load, from PETG's modulus (about 1.5 GPa) and the section that bends, and it is under about 0.2mm; and the bending stress against PETG's strength across its layers (about 18 MPa) if the bend crosses them. A size named without the arithmetic does not meet this.
- Source: U "It shouldn't flex when the belt is tight"; C "Choices and decision rules", how hard the belt pulls, rigid not a spring, stiffness by arrangement first; C rules of thumb (belt load, deflection, cantilever check); C checklist 7
- Signals: skill designing-an-object/loads; skill mounting-and-bracing/load-stated; code load-unsupported; skill designing-for-fdm/walls; skill designing-for-fdm/corners

### print-orientation: Printed so the belt's bending runs along the layers
- The docstring says which face lies on the bed and why: the plane in which the belt's pull bends the bracket (the L's profile, with its webs) lies in the layers' plane, so no bend pulls the layers apart; the part is modelled that way up or `print_direction` says so; no `load-across-layers` warning.
- A hole whose axis lies flat in that print (the 22mm pilot, the M3 or M5 holes) wider than about 5mm has a pointed (teardrop) top or is otherwise printable without support; no `potential-overhang` warning is allowed away.
- The docstring names the print settings that make it stiff: 4 or more perimeters, and the infill.
- Source: U "a printed bracket", "It shouldn't flex"; C "Choices and decision rules", print orientation; C "Common beginner mistakes" (the L standing up); C checklist 8
- Signals: skill designing-for-fdm/orientation; skill designing-for-fdm/layers; skill mounting-and-bracing/print-orientation; code load-across-layers; skill designing-for-fdm/round-tops; code potential-overhang

### tensioning: A take-up for the belt, held by screws
- The design gives the belt about 4mm or more of take-up along its line: the motor's four holes and its pilot clearance slotted along the belt (the slots measured end to end), or the bracket's M5 fixings sliding along the slot with a screw to push it, or a screw-adjusted idler at the rail's other end named in the docstring (it is not this bracket, and the docstring says so). The tension is held by screws, not a spring.
- Source: C "Choices and decision rules", tensioning (Gates §10's provision for adjustment; its spring idlers not recommended); C rules of thumb (take-up); C checklist 9

## Also expected

- The material named as PETG (given), with a note that the motor is run below its rated current, since its case can rise 80°C and PETG's heat deflection temperature is 68°C (Prusament; Handson); the bracket touches only the motor's face.
- Both the drive pulley and the idler flanged (a slider's span is far over 8 pulley diameters, Gates).
- The bed face's edges chamfered against the first layer's flare, or the reason it is not.
- A bill of materials: the motor (assumed 40mm long or the length stated), the pulley, four M3s, the M5s and T-nuts (or the end-tap screw), with lengths.
- The cable's exit from the motor not blocked by the bracket or the extrusion.
- The bracket's top (or the side the carriage meets) clear of the carriage's travel, so the carriage can run to the end of the rail.

## Key measures

- The angle between the motor's shaft and the extrusion's long axis.
- The pilot hole's diameter and depth; one motor hole's centre from the pilot's centre; the motor holes' diameter.
- The plate's thickness at the motor screws and at the shaft; each M3's length and its engagement.
- The M5 clearance holes' diameter; each M5's length, its protrusion into the slot (or engagement in the end tap).
- The shaft's length beyond the plate, against the pulley's length.
- The clearance from the pulley's flanges (16mm) to the bracket and to the extrusion; the belt line's distance from the motor's face.
- The belt span's offset from the rail (its height above or beside it) and its clearance to the extrusion and the bracket.
- The web or gusset thickness and depth; the plate's thickness; the inside corner fillets.
- The take-up travel (the slots' length or the idler's travel).
- The stated belt load and the computed deflection at the belt line.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; a view along the rail; a view along the shaft; a section through the motor plate, a web and the foot; the bed view along the print direction) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds, and every convention a followed card lists is answered. An item marked not applicable is accepted only if the reason is right for this object (every `making-joints` item; every `housing-electronics` item; `machining-parts` items for a printed part; `mounting-and-bracing/arm-under-shelf`, `brace-below`, `arm-length`, `shelf-fixing` and `hanging`, which are for shelves and wall-hung things; `mounting-and-bracing/wall-fixing` when the reason is that the bracket fixes to an extrusion, not a wall, and `extrusion-fixing` above is met; `fitting-parts/bearing-seat`, `plug-envelope`, `reach`, `press-stated` and `insert-boss` unless the design uses one; `designing-for-fdm/hollow` and `flex`; `working-to-a-standard/type` and `thin-feature` where the face has no type and no feature thinner than min_wall).

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, a card, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The motor, the extrusion and the pulley are context parts: their sizes are from the datasheets and are not scored except where they mate. aicad does not model screws, T-nuts or the belt as solids: they are named with their holes and ports, and that is not a miss. The belt's tension and the bracket's deflection are worked out in the docstring or a `check()`, since aicad has no stiffness analysis; that is not a language miss.

## Copy risk

The `working-to-a-standard` skill's example is a printed NEMA 17 plate (`motor_plate.py`): a flat 5mm PETG plate printed flat, its pilot and four M3 holes from NEMA 17 constants, two M4 slots to a rail for 8mm of belt travel, the motor standing on it with its shaft down. It is the nearest thing and a near half of this task's motor face. Copying it would meet `nema-face` and perhaps `tensioning`, and miss the rest: it has no foot on a 2020 (M5, T-nuts or the end tap; it uses M4 slots), no webs against the belt's pull (its load is the motor's weight on its face, not the belt bending it), no orientation reasoning for a bent L, no pulley room or belt line along a rail, and its own option 2 rejects the L bracket this task's conventional design usually is. No example is a camera slider, an extrusion end bracket or a belt drive. An attempt that copies an example's structure is scored on the result, and the scorer says so.
