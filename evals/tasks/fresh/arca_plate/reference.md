# An Arca-Swiss quick-release plate for a camera (CNC, aluminium 6061): the conventional design (the scorer's reference)

Fresh. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional plate is a 90mm bar of 6061-T6, 38mm wide at its bottom with 45° dovetail bevels on both long sides (to about 32.8mm, the edge about 5mm tall), about 10mm thick, a captive 1/4-20 UNC screw in a counterbored slot along its centre line protruding 4.5mm, an anti-twist lip at one end, M3 safety-stop screws at its ends, Type II anodized (RRS BP-CS; AFX's measurements; ISO 1222:2010). This is the scorer's reference; never shown to an agent.

## Must-haves

### dovetail-profile: The Arca dovetail, 38mm with 45° bevels, the right way up
- The plate is 37.9 to 38.2mm wide at its bottom face (the face on the clamp) and its two long sides bevel inward at 45° (±1°) going up, to about 32.8mm (32.5 to 35mm, the makers' measured and stated values), the dovetail's edge (the bottom face to the top of the bevel) 4.8 to 5.6mm tall, so a clamp's jaws (3.9 to 4.9mm) bear on the bevels and pull the plate down. A plate wider at its top than its bottom, or a bevel at another angle, is not met.
- The bevels run the full length on both long sides, and nothing above them overhangs a jaw. Measured on the built model (a section across the plate).
- Source: U "clicks into my tripod head, which takes the usual Arca-Swiss plates"; C "Conventional structure", the profile (Tripod head article; RRS; Ulanzi; AFX); C table; C checklist 1
- Signals: skill working-to-a-standard/every-dimension; skill working-to-a-standard/measured

### plate-length: About 90mm long, the dovetail along its length
- The plate is 85 to 95mm long, the user's "about 90mm", with the dovetails along its long sides so the camera slides fore and aft in the clamp; about 9.5 to 11mm thick (Hejnar 3/8in, RRS 0.4in), the lip, if any, above that.
- Source: U "about 90mm long, the length of the camera's base"; C "Choices and decision rules", the dovetail along the length; C table (Hejnar; RRS); C checklist 1
- Signals: skill designing-an-object/measured

### camera-screw: A captive 1/4-20 screw protruding 4.5mm, its head below the bottom
- One 1/4-20 UNC screw (ISO 1222) through a slot on the plate's centre line along its length, the slot 6.5 to 6.8mm wide (the 1/4in close to free clearance, from the screw), so the screw can be placed under the camera's socket.
- From the bottom, a counterbore along the slot takes the screw's head wholly below the bottom face (for a 1/4in cap screw 11.1mm wide; or the named screw's head plus clearance) with about 3mm or more of plate left under it, and the screw is captive (a named retainer, an O-ring or a thread relief) so it does not drop out.
- The screw protrudes 4.5 ±0.2mm above the top face (ISO 1222's bolt), less than the socket's 5.5mm depth: a `check()` from the screw's length, the counterbore's floor and the top face, or a measure; the screw named in the docstring with its length.
- Source: U "It screws into the camera's tripod socket"; C table (ISO 1222 Figure 1; AeroElectric; Engineers Edge); C "Choices and decision rules", the screw; C checklist 2
- Signals: skill machining-parts/heads; skill machining-parts/holes; skill fitting-parts/from-mating-part

### anti-twist: Stopped from twisting by more than friction
- A feature that bears on the camera body and stops it turning about the screw: a lip or flange across one end of the top face, about 3mm tall (2 to 6mm), square to the top, its inner face where the camera's back (or front) sits when the slot is set; or ISO 1222's stabilizing-lock pin (4mm, 14mm from the screw) where the camera has the hole, said so.
- A pad or the screw's friction alone is not met. The docstring says how the lip meets the camera (assumed: its base flat, the lip against its back), and that the slot lets the plate slide up to it.
- Source: U "mustn't twist on the camera when I tilt the lens up or down"; C "Conventional structure", anti-twist (Tripod head article; AFX; RRS BP-CS; Kirk PZ-122; Hejnar); C "Choices and decision rules"; C checklist 3

### bearing-face: A flat top under the camera, free of protrusions
- The top face where the camera's base sits is one flat face with nothing standing above it inside the camera's footprint (the lip stands outside it); any recess round the screw is at most 12mm across (ISO 1222 clause 4); its flatness, or the face as one planar face, stated or measured.
- Source: U "It screws into the camera's tripod socket"; C "Conventional structure", the bearing face (ISO 1222 clause 4); C checklist 4

### safety-stops: Removable stops at both ends
- A safety stop near each end of the plate, on the bottom face (or the dovetail's lower edge), that catches the clamp's jaws if the clamp loosens: M3 screws in tapped holes (2.5mm tap drill, at least 1.5 × D of thread, the thread named) or removable pins, said so, removable so the plate can slide in sideways.
- Source: C "Conventional structure", safety stops (Tripod head article; RRS M3 stop screw; AFX); C rules of thumb; C checklist 5
- Signals: skill machining-parts/holes

### machined-6061: Cut from 6061-T6 plate in two named setups, edges broken, anodized
- The docstring names the stock (6061-T6 plate, about 10mm or 3/8in thick, a little over the part) and the setups: the top (the top face, the bevels by a named cutter, a 90° chamfer mill or a 45° dovetail cutter, the slot and the lip) and the bottom (the counterbore, the stop holes); a `check()` keeps the part within the stock.
- Every vertical inside corner (the slot's ends, the counterbore, the lip's root) is round, at least the cutter's radius; every outside edge is broken 0.2 to 0.5mm, the dovetail's included; Type II anodize named, with its few µm of growth said to be inside the clamp's range or allowed for on the width.
- Source: U "Machined aluminium"; C "Choices and decision rules", machining and finish (Harvey Tool; R §11; Anoplate; RRS BP-CS); C checklist 6
- Signals: skill machining-parts/stock; skill machining-parts/setups; skill machining-parts/inside-corners; skill machining-parts/edges

### walls-holes: Metal walls at least 0.8mm, standard holes
- No wall is under 0.8mm: between the counterbore and the bevels, between the slot and the stop holes, under the lip: `min_wall(t)` in `checks()` with the metal figure and no `thin-wall`; the counterbore and the stop holes measured to the nearest outside face. Each hole is a standard size (clearance from the screw, the M3 tap drill), and each hole's depth at most 4 × its diameter.
- Source: C rules of thumb (R §11; machining-parts numbers); C checklist 7
- Signals: code thin-wall; check min_wall; skill machining-parts/walls; skill machining-parts/pocket-depth

### standards-named: ISO 1222 and the makers' profile named, every size a constant
- The docstring names ISO 1222:2010 for the screw (thread, protrusion, the bearing face) and the Arca-Swiss makers' profile (38mm, 45°, its source: a maker's page or a measured plate) and says there is no published Arca standard; each of those dimensions is a named constant with its source on its line, values from a maker or a measurement marked typical.
- Source: C "Method" (no published Arca standard); C checklist 8
- Signals: skill working-to-a-standard/named; skill working-to-a-standard/constants

## Also expected

- The camera's base (a flat block with its socket and the back face the lip bears on) and the clamp's jaws as context in an `Assembly`, with the screw's reach into the socket and the jaws on the bevels measured; `no_interference` between the plate and the camera.
- The camera's weight, or the moment from tilting the lens, as the load the lip takes, stated.
- A rubber or cork pad on the top face as an addition to the lip, its recess shallow.
- A note on the alternative: an L-plate if the camera is to be turned on its side, or a camera-specific plate.
- The seating torque of the camera screw, with its source.

## Key measures

- The width at the bottom face and at the top of the bevels; the bevel's angle; the dovetail edge's height.
- The plate's length and thickness.
- The slot's width and length; the counterbore's width and depth; the screw's protrusion above the top face.
- The lip's height and its inner face's position.
- The stop holes' positions and tap drill.
- The thinnest wall.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; an end view along the plate showing the dovetail; a section across the plate through the screw; the bottom) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object (`machining-parts/turned` is not applicable to a milled plate; `machining-parts/tolerances` is applicable, since the dovetail's width is the one fit).

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

aicad has no threads or inch screws in its catalogue: a tapped hole is its tap drill with the thread named, and the 1/4-20 screw is defined by the author from ISO 1222's numbers; neither is a miss. The 45° bevel may be modelled as a chamfer or a profile; either is scored on the measured shape.

## Copy risk

No example is a camera plate or a dovetail. The nearest is the `machining-parts` skill's `adapter_plate` (a milled 6061 plate with counterbored cap screws and a recess, two setups); it has no dovetail, slot, lip, safety stop or ISO 1222 screw. The `working-to-a-standard` skill's `motor_plate` has slots, printed. An attempt that copies an example's structure is scored on the result, and the scorer says so.
