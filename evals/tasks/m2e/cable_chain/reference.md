# A printed snap-together cable chain for a 3D printer's bed: the conventional design (the scorer's reference)

M2e. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional printed chain is a run of identical PETG links, each a box round the cables (two cheeks, a floor, a roof), joined by pins on one link's inner cheeks snapping into holes in the next link's outer cheeks, with a stop at full bend and a stop at straight, and two end brackets screwed to the frame and to the bed's carriage. Its cavity is the bundle plus 10% and 1mm all round, its bend radius set by the pitch and the stop angle and checked against the cables' flexing radius, and it prints upright with no support. No published standard governs it; the chain makers' design rules do. This is the scorer's reference; never shown to an agent.

## Must-haves

### chain-assembly: Identical snap-together links and two end brackets, the bend shown
- The link is one `Part` (process fdm, material PETG), used for every link; the fixed and the moving end brackets are their own `Part`s (PETG); an `Assembly` places the brackets and enough links to show a straight run and the whole 180° bend, each link jointed to the next at its pivot and turned by its stop angle in the bend.
- The docstring states the number of links for the whole chain (see `length-travel`); the assembly may show fewer.
- Source: U "a printed cable chain, the snap-together kind", "I can snap the links together myself"; C "Conventional structure"; C checklist 1
- Signals: skill designing-an-object/pieces

### cavity: A cavity sized from the bundle, with clearance and fill stated
- The link's clear inside width is at least 17mm and its clear inside height at least 10mm (the 15 × 8mm bundle + 10%, and at least 1mm clear all round), measured on the built link between the cheeks and between the floor and the roof, at the narrowest place along the link (a pin boss, a crossbar or a stop cam inside the cavity counts).
- The docstring (or a `check()`) computes the fill: the cables' cross-section (the assumed cables' areas, or the 120mm² bundle envelope) is at most 60% of the cavity's area.
- The inside height is no more than about 13mm (the bundle under 60% of it), unless the docstring says the cables are sleeved into one bundle or divided.
- Source: U "The cables together are about 15mm wide and 8mm thick", "without pinching them"; C "Choices and decision rules", inner size and not too roomy (igus, KabelSchlepp); C rules of thumb; C checklist 2
- Signals: skill designing-an-object/measured

### bend-size: The 80mm curve read, stated and measured
- The docstring says how "a curve about 80mm across" is read: the loop's outside height (2R + the link's outer height, igus's H) or the bend's diameter at the pivot line (2R), marked assumed.
- That dimension is 72 to 88mm (the user's "about 80mm"; ±10% is this reference's band), measured on the built assembly's 180° bend.
- The pivot-line radius R is stated, and the docstring gives the outside height H = 2R + the link's height (the space the loop needs) whichever reading is chosen.
- Source: U "the chain has to bend round a curve about 80mm across"; C "Choices and decision rules", reading the 80mm; C "Typical sizes" (H); C checklist 3
- Signals: skill designing-an-object/measured

### cable-radius: The cables' flexing radius checked at their inner surface
- The docstring names the cables assumed in the bundle (for a bed: the heater pair and the thermistor pair, with diameters, or another stated set), and their minimum radius for continuous flexing: a maker's figure, or 7.5 × d (hi-flex) or 10 × d (standard continuous-flex) of the largest cable.
- It checks that radius against the radius at the cables' inner surface in the bend (about R − inner height / 2 when R is to a mid-height pivot), not against the chain's centre line, in a `check()` or a worked line.
- Where it does not pass (for example an 8mm single cable, or 3.5mm standard cables at a 28mm inner surface), the docstring says so to the user and what to do (flex-rated cable, or a larger curve).
- Source: U "bend round a curve about 80mm across without pinching them"; C "Choices and decision rules", bend radius against the cables (KabelSchlepp, Lapp); C checklist 4

### pitch-stops: Pitch and stop angle make the radius; a stop at straight
- Each joint has a positive stop at full bend and one at straight (or at a stated few degrees of upward camber), each a face of one link meeting a face of the next, so the chain can neither over-bend nor sag into a reverse bend.
- The stop angle θ and pitch p match the radius: θ = 2 asin(p / 2R) within about 1°, worked in a `check()` or the docstring from the model's params, and θ is at most 45°, so at least 4 links make the 180°.
- `no_interference` passes between two adjacent links both straight and at full bend (the bent pair placed by the stop angle).
- Source: U "bend round a curve", "without pinching them"; C "Choices and decision rules", pitch and stop angle, the stop the other way (NopSCADlib, igus series 04); C checklist 5

### snap-pivot: A pin-and-socket snap within PETG's strain, with a running clearance
- The pivot is a pin on one link's cheek in a hole (or socket) in the next link's cheek, coaxial across the chain; the pin has a lead-in (a chamfer or cone) so the cheeks spring over it.
- The docstring (or a `check()`) computes the snapping cheek's strain from its free length l, thickness h and the pin's undercut y (ε = 1.5 y h / l² for a constant section, or Bayer's tapered formula), and keeps it at or under about 3.5% (links snapped once) or about 2% (if it says links are taken apart again); the flexing cheek has a root fillet at least half its thickness.
- The hole is sized from the pin (`fit()` or `clearance()`, or a stated clearance param), with about 0.2 to 0.5mm on the diameter and a stated side clearance between the cheeks, measured on the model (a `gap()`, or a measure).
- Source: U "the snap-together kind", "I can snap the links together myself"; C "Choices and decision rules", the snap and the running clearance (Bayer, Prusament, Hubs, NopSCADlib); C checklist 6
- Signals: skill designing-for-fdm/flex; skill fitting-parts/from-mating-part

### print-orientation: Each link prints upright with no support, its snap flexing in the layers
- The docstring says how the link lies on the bed (floor or roof down, cheeks standing, or `[fdm] print_direction`), and that it prints with no support material.
- In that orientation the snapping cheek bends in the bed's plane and the pins' axes lie along the bed; there is no `load-across-layers` warning.
- Holes in standing walls are round only up to 5mm across, else teardropped or pointed; the roof over the cables is a bridge of about 10mm or less, allowed narrowly with its span, or is arched or pointed, or the closure is a separate piece printed flat; no other `potential-overhang` warning.
- Source: U "a printed cable chain"; C "Choices and decision rules", print orientation (Hubs, Prusament); C checklist 7
- Signals: skill designing-for-fdm/orientation; skill designing-for-fdm/layers; skill designing-for-fdm/round-tops; skill designing-for-fdm/bridges; code potential-overhang; code load-across-layers

### smooth-inside: No sharp edge on the cables' path
- Every edge the cables can touch inside the cavity, crossbars and the cavity's ends at each joint included, is rounded or chamfered (about 0.5mm or more, `typical`), seen on a section along the chain; no pin, screw head or stop cam stands into the cavity's clear size.
- Source: U "without pinching them"; C "Conventional structure", inside (igus E2/000, KabelSchlepp); C checklist 8

### end-brackets: Fixed and moving brackets, screwed, with strain relief
- Each end bracket carries the link's pin or socket at one end and is fixed by two or more screws in holes sized from the screw (`clearance()`), the screw named (M3, or M5 for a 2020-extrusion frame, assumed).
- The docstring puts the moving bracket on the bed's carriage, not on the heated plate (PETG softens at about 68°C), and the fixed one on the frame, both assumed.
- Each bracket has a cable clamp or cable-tie slots so the cables are held off both ends of the chain.
- Source: U "to guide the cables to my 3D printer's moving bed"; C "Conventional structure", end brackets; C "Choices and decision rules", material and strain relief (Prusament, KabelSchlepp, igus); C checklist 9
- Signals: skill fitting-parts/from-mating-part

### length-travel: The travel assumed and the chain's length worked out
- The docstring assumes the bed's travel (about 210 to 250mm for a bed-slinger, say which, marked assumed) and where the fixed end sits, and works out the chain's length (S/2 + πR + 2p with the fixed point at the centre of travel, or S + πR + 2p at an end) and the number of links, rounded up.
- Source: U "to guide the cables to my 3D printer's moving bed"; C "Choices and decision rules", travel and length (KabelSchlepp, igus, Ender-3, MK4); C checklist 10

## Also expected

- The pivot at the link's mid-height, so the cables in the middle keep their length as the chain bends.
- At least 5 links in the 180° bend (θ about 36° or less), for a rounder roll than NopSCADlib's 45°.
- A note that the cables should be flex-rated (stranded, PVC, PUR or silicone jacket), not ordinary solid or taped cable (KabelSchlepp).
- The flexing cheek tapered towards its tip; walls at least 1.2mm (`min_wall()`); a 0.4 to 0.5mm chamfer on the bed face's edges.
- The space the loop needs above it stated (H × 1.1 or H + 5mm).
- A way to get the cables in: links that open (a snap-on crossbar), or the docstring saying the cables are threaded before the connectors are fitted.

## Key measures

- The link's clear inside width and height, at the narrowest place.
- The link's outer width and height, and its pitch.
- The stop angle, and the pivot-line radius R of the built bend.
- The loop's outside height (2R + link height) and its 2R, on the assembly.
- The pin's diameter and its height (the undercut), the hole's diameter, the cheek's thickness and free length.
- The gap between adjacent cheeks.
- The end brackets' screw holes.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; a side view along the pivot axis showing the bend; a section through a joint along the pivot axis, pin in its hole; a section across a link through the cavity) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object (`designing-for-fdm/hollow` and `designing-for-fdm/standard` are not applicable: a link is a box section, not a pocket over a solid base, and no published standard governs a printed cable chain; `designing-an-object/loads` is accepted either with a load stated where the brackets bear on the frame and the carriage, or as not applicable with the reason that the chain carries only its own and the cables' few grams; `mounting-and-bracing`'s shelf, bracket and hanging items are not applicable).

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The 80mm is approximate (72 to 88mm for whichever reading the docstring states). The cables are not modelled as solids; they may be a `Tool` or an envelope, and leaving them out is not a miss. The assembly need not show the whole chain's length, only enough links for the straight run and the 180°.

## Copy risk

No example is a chain, a hinge or a snap joint. The nearest are `examples/enclosure` (a printed PETG `Shell` case with a lid and a lip) and `examples/knob` (a revolved part with a fitted bore). Neither has a pivot, a snap, stops or repeated parts placed by joints, so copying them gives no part of this design. An attempt that copies an example's structure is scored on the result, and the scorer says so.
