# A bracket to hang a monitor under a shelf (CNC, aluminium 6061): the conventional design (the scorer's reference)

Fresh. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional answer is an under-shelf (ceiling-style) VESA mount: a plate fixed to the shelf's underside, a stiffened drop, and a VESA MIS-D 100 pad that the monitor's four M4 screws pull against, with the shelf fixings through-bolted (or their withdrawal worked out) for about four times the monitor's weight. This is the scorer's reference; never shown to an agent.

## Must-haves

### vesa-pad: The standard's 100mm pattern on a pad that fits the monitor's flat area
- Four holes on a 100 × 100mm square, centred on the pad, each 5mm (FDMI's pad hole) or an ISO 273 M4 clearance from `clearance()` (4.5mm or more), never 4mm or a bare round number; one hole's centre measured on the model.
- The face that bears on the monitor is no larger than 115 × 115mm with rounded corners (FDMI's pad), so it sits inside the monitor's 117 × 117mm flat area; nothing else of the bracket touches the monitor's back.
- The docstring names the standard (VESA FDMI, Part D, MIS-D 100), each fixed dimension a named constant with its source.
- Source: U "the usual VESA holes on the back, 100 by 100mm"; C "The numbers for this monitor" (FDMI §5.2.1, §5.2.5, §5.6); C checklist 1, 3
- Signals: skill working-to-a-standard/named; skill working-to-a-standard/constants; skill working-to-a-standard/pattern; skill working-to-a-standard/mating-side; skill fitting-parts/from-mating-part; skill machining-parts/holes

### m4-screws: Four M4 screws, each the right length for the pad
- Four M4 × 0.7 screws join the pad to the monitor, named on the pad's port `hardware=` (or a bill of materials) and in the docstring, each as long as the pad is thick at its hole plus about 7.4mm (FDMI's 10mm screw in a 2.6mm pad), so no screw reaches more than about 10mm into the monitor: either the pad is about 2.5 to 3mm thick at the holes (a spot face or counterbore from the back of a thicker plate) and the screws are 10mm, or the stated screw length equals the plate's thickness there plus 7 to 8mm.
- Each screw's head has a flat seat on the pad's far side and is reachable with a driver in the stated assembly order (see `install-order`).
- Source: U "the usual VESA holes"; C "Conventional structure", screw length; C "Choices and decision rules", screw length; C checklist 2
- Signals: skill machining-parts/heads

### shelf-fixing: Through-bolted to the shelf, or the screws' pull-out worked out
- The plate under the shelf is fixed by at least four fixings spread over it (rows about 60mm or more apart), into the shelf's face, none into its edge, each hole a clearance from `clearance()`.
- Through-bolts (M5, M6 or 1/4-20) with a large washer under a locking nut on the shelf's top are the convention, and are met as they are. Threaded inserts or T-nuts in the shelf also meet this. Wood screws meet this only if they are at most about 15mm long (3mm or more of the 18mm left above the tip) and the docstring or a `check()` gives their withdrawal from a named source (the Wood Handbook's p = 108.25 G² D L with a stated G, the plywood reduction and the one-sixth allowable), against the load in `load-margin`.
- Source: U "The shelf is 18mm plywood", "safe hanging there every day"; C "Choices and decision rules", fixings into 18mm plywood; C rules of thumb (Wood Handbook); C checklist 4
- Signals: skill fitting-parts/from-mating-part

### load-margin: Designed for about four times the monitor's weight, stated with a source
- The docstring (or a `check()`) states the design load as about four times the monitor's 4kg (16kg, about 157N), naming its source (Dell's 4 × bracket rating, or IEC 62368-1 §8.7's added three times), and works out from it: the worst fixing's tension including the moment of the monitor's centre of gravity forward of the drop (its offset stated, assumed if not given), and the stress or stiffness at the bracket's corner against 6061-T6's sourced properties.
- The monitor's weight is stated as a `load=` on the face ports where it is carried (the pad's face against the monitor, and the shelf plate's face against the shelf), each pointing into its face as the skills say, with no `load-unsupported` warning.
- Source: U "weighs about 4kg", "It has to be safe hanging there every day"; C "Choices and decision rules", safety margin; C rules of thumb (load, prying, 6061-T6); C checklist 5
- Signals: code load-unsupported; skill designing-an-object/loads; skill mounting-and-bracing/load-stated

### stiff-corner: A drop braced at its corner, so the screen does not bounce
- The corner between the shelf plate and the drop is stiffened (a gusset or ribs between them, or a section at least as thick as the plates, filleted), on the side away from the monitor and clear of it; the inside corner at the bend is radiused, not sharp.
- Source: U "safe hanging there every day"; C "Common beginner mistakes" (a springy bracket); C rules of thumb (6061-T6, stiffness); C checklist 6
- Signals: skill machining-parts/inside-corners

### monitor-assembly: An Assembly of the bracket, the monitor and the shelf
- An `Assembly` places the bracket, the monitor as a context part (process "none": a 24-inch case about 540 × 320 × 50mm, assumed, its four M4 holes 100 × 100mm at the centre of its back, 4kg) and the shelf as a context part (18mm plywood, its front edge and size assumed), the monitor jointed to the pad by its hole pattern and the bracket to the shelf's underside.
- `no_interference` holds between the monitor and the bracket and between the monitor and the shelf; the monitor's top edge is below the shelf's underside with a stated gap for cables (a `gap()` or measure); the screen's height below the shelf is a param, assumed and stated.
- Source: U "hang my 24-inch monitor under the shelf above my desk"; C "The numbers for this monitor"; C checklist 7
- Signals: skill designing-an-object/pieces; check no_interference; check gap

### install-order: It can be put up and taken down
- The docstring states the order: the bracket fixed to the shelf (each bolt or screw reached from below or from the shelf's top), then the monitor offered up and its four M4 screws driven, or, for a two-piece bracket, the pad screwed to the monitor on the desk, hooked on and locked by a screw. Each fastener is reachable in that order with a driver or spanner, shown on the model (a section or a measure of the space round each head), and the reverse order takes it down.
- Source: U "instead of using its stand", "every day"; C "Choices and decision rules", one piece or two; C "Common beginner mistakes" (no thought for putting it up); C checklist 8

### machined-from-stock: Milled from named stock, in named setups, with broken edges
- The docstring names the stock (a 6061 plate's thickness, or an angle or block) and the setups; a `check()` keeps the part within the stock. Holes are standard sizes, inside corners of pockets and steps are radiused about 1.3 × the cutter's radius, and every outside edge is broken 0.2 to 0.5mm (it hangs at head height), with no wall under 0.8mm (`min_wall(t)` with the metal figure; no `thin-wall`).
- Source: U "Machined aluminium is fine"; C rules of thumb (R §11; `machining-parts` numbers); C checklist 9
- Signals: skill machining-parts/stock; skill machining-parts/setups; skill machining-parts/edges; skill machining-parts/walls; code thin-wall; check min_wall

## Also expected

- The fixings named in a bill of materials: four M4 screws of the stated length, and the shelf bolts with their washers and nuts (or the inserts or screws).
- A note that a 24-inch display falls in FDMI's Part E by diagonal, but the user's monitor carries MIS-D 100 as most 24-inch monitors do, so Part D's pad applies.
- The screen's height and tilt checked against OSHA's guidance (top at or below eye level), or the drop left as a param the user sets.
- The monitor's cables and ports clear of the drop.
- A two-piece (hook-on) bracket considered as an option, with the reason for the choice.

## Key measures

- The pad's hole spacing (one hole's centre to the next) and the holes' diameter.
- The pad's bearing face's size.
- The pad's thickness at the screw holes, and the stated screw length.
- The shelf fixings' holes, their number and the spacing of their rows.
- The monitor's top edge to the shelf's underside.
- The plate thicknesses and the corner's section.
- The thinnest wall.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; a view from behind the monitor showing the pad; a section through the corner and a fixing) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object (`machining-parts/turned` is not applicable to a milled bracket; `mounting-and-bracing/arm-length` is not applicable, there being no shelf on an arm; `mounting-and-bracing/wall-fixing` is answered by the shelf fixings, not marked not applicable).

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The 100 × 100mm pattern is exact; the monitor's case size is the agent's assumption and is not scored beyond being stated. aicad has no threads: the M4 screws and the shelf bolts are named, not modelled as threads; that is not a miss.

## Copy risk

No example is a monitor mount or a VESA pad. The nearest are the `machining-parts` skill's `adapter_plate` (a milled 6061 plate carrying a gearbox on four M4 screws and fixed by counterbored M5 screws), the `working-to-a-standard` skill's `motor_plate` (a printed plate with a standard's hole square) and the `mounting-and-bracing` skill's `hanger` and `examples/wall_bracket.py` (printed wall brackets with a gusset under an arm). None hangs a load from the underside of a shelf, none has the VESA pattern or pad, and none works out fixings in plywood. An attempt that copies an example's structure is scored on the result, and the scorer says so.
