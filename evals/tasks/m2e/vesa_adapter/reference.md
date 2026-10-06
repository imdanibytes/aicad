# An adapter plate from a monitor's 75mm VESA pattern to an arm's 100mm one (cnc, aluminium 6061): the conventional design (the scorer's reference)

m2e. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional adapter is one flat 6061 plate, about 120mm square and 8mm thick, carrying the monitor's 75 × 75mm M4 pattern and the arm's 100 × 100mm M4 pattern about one centre. The 75 holes are clearance holes, countersunk (or counterbored) from the arm side so the screws into the monitor sit flush; the 100 holes are tapped M4 for the arm's screws, deep enough for 2 × M4 of thread and no deeper than the plate. The monitor-side face bears on the monitor's flat VESA pad, the arm's plate on the arm-side face, and every screw's length is chosen so it neither bottoms out in the monitor nor pokes through the plate. Edges broken, corners rounded, bead-blasted and anodized. This is the scorer's reference; never shown to an agent.

## Must-haves

### plate: One machined 6061 plate from named stock, about 112 to 125mm square
- One `Part` with process `cnc` and material aluminium 6061; the docstring names the stock it is cut from (a plate thickness, 8mm conventionally, or 6 to 10mm with its reason tied to the thread it must carry) and a `check()` keeps the part within it.
- The outline is square (or near square) about the patterns' centre, 112 to 125mm a side, measured on the built model; not a slab much bigger than the arm's plate.
- Source: U "I need an adapter plate to go between them", "Machined aluminium, please"; C "Conventional structure" (size and thickness); C "Typical sizes"; C checklist 1
- Signals: skill designing-an-object/pieces; skill machining-parts/stock; skill designing-an-object/intake

### patterns: Both VESA patterns square, concentric and aligned
- Four holes on a 75.0 × 75.0mm square and four on a 100.0 × 100.0mm square (±0.1mm, the shop's default), both centred on the same point (the plate's centre) with their sides parallel, so the monitor hangs on the arm's axis; one hole of each pattern has its centre measured on the model (`aicad measure`).
- The docstring names the standard (VESA FDMI, MIS-D 75 and 100, M4) and the sizes come from named constants, not loose numbers.
- Source: U "the bigger 100mm VESA holes", "the small 75mm pattern"; C "Conventional structure" (one plate, two patterns); C "Common beginner mistakes" (not concentric); C checklist 2
- Signals: skill working-to-a-standard/pattern; skill working-to-a-standard/named; skill working-to-a-standard/measured; code card-available; code follows-rule

### monitor-fixing: The monitor's screws through clearance holes, heads flush, and the right length
- The 75 holes are M4 clearance holes (4.3 to 4.8mm, from `clearance()` or ISO 273), with a 90deg countersink for ISO 10642 M4 heads (about 9.2 to 9.6mm across) or a counterbore for ISO 4762 M4 heads (about 8mm across), cut from the arm side, so the head's top is at or up to about 0.5mm below the arm-side face, with 3mm or more of metal under it.
- The screws are named (standard, M4, length), and their length is worked out: the reach past the adapter's monitor face is 4 to 7.4mm (an 8mm plate: ISO 10642 M4 × 12 to 14), never more than the FDMI's 7.4mm, stated with the arithmetic in the docstring or a `check()`.
- Source: U "my old monitor only has the small 75mm pattern on the back"; C "Choices and decision rules", countersunk or counterbored and thread in the monitor (Wikipedia 7.4mm; MonitorArmGuide); C rules of thumb (screw length); C checklist 3, 4
- Signals: skill machining-parts/heads; skill fitting-parts/from-mating-part; skill machining-parts/holes

### arm-fixing: The arm's screws in tapped holes, enough thread, and no tips through the plate
- The 100 holes are tapped M4 × 0.7 (a 3.3mm tap drill, the thread named on the port's `hardware=` and in the docstring), from the arm side, with at least 6mm of thread (1.5 × M4; 8mm, 2 × M4, conventional), each entry chamfered. Clearance holes with nuts on the monitor side do not meet this.
- The arm's screws are named with a length for the arm plate's thickness (stated, assumed 2 to 3mm if not given): they get at least 6mm of thread and their tips stop at or short of the adapter's monitor face (an 8mm plate and M4 × 10), shown by arithmetic in the docstring or a `check()`; or the holes are blind with the screws shorter than the hole.
- Source: U "My new monitor arm only has the bigger 100mm VESA holes"; C "Conventional structure" (the 100 holes are threaded); C "Choices and decision rules", thread in the plate (Nord-Lock, Hubs) and the arm's screws; C checklist 5, 6
- Signals: skill machining-parts/holes

### faces: The monitor side seats on the VESA pad, the arm side is flat and clear
- The monitor-side face is flat over at least the 75 pattern's pad (about 92mm square: the hole centres plus 8.5mm) and is the face that bears on the monitor; the docstring says how the plate seats: the monitor's back assumed flat beyond the 100 pattern (marked assumed, the user told to check, spacers named for a recessed pad), or a raised land on the monitor side no bigger than the pad so only the land bears.
- The arm-side face is flat with nothing standing on it (no head, boss or screw above it within the arm plate's footprint), so the arm's plate bears on it; a render or section shows both faces.
- Source: U "an adapter plate to go between them"; C "Conventional structure" (which face bears on which; Wikipedia's clearance area); C "Choices and decision rules", seating on the pad; C checklist 7
- Signals: code port-obstructed; skill designing-an-object/loads

### edge-distance: Every hole clear of the edge and of its neighbour
- Each 100 hole's centre is at least 6mm from the plate's edge (EN 1993-1-8's 1.2 × the hole, rounded up), and no countersink, counterbore or tapped hole breaks into another or into the edge (the 75 and 100 holes on each diagonal are 17.7mm apart), measured or checked on the model.
- Source: C "Typical sizes" (hole centre to edge); C rules of thumb (diagonal spacing, edge); C "Common beginner mistakes" (holes too near the edge); C checklist 8
- Signals: skill machining-parts/walls

### load-stated: The load and its margin stated on the faces that bear
- The docstring states the load: the monitor's 3kg (given) plus the plate's own mass, with a factor of about 4 (UL 2442) or another stated with its reason, and notes it is within MIS-D 75's 8kg; the faces that bear carry it as `load=` (the monitor-side face, where the monitor hangs on the plate, and the arm-side face, where the arm carries it), the hole-pattern ports carrying none; no `load-unsupported` or `load-unstated` warning.
- Source: U "The monitor weighs about 3kg"; C "Choices and decision rules", load (UL 2442; Wikipedia's 8kg); C rules of thumb (load, pull-out); C checklist 9
- Signals: code load-unsupported; code load-unstated; skill designing-an-object/loads; skill mounting-and-bracing/load-stated

### machinable: One or two setups, named
- The docstring names the setups (one or two), each with the faces clamped and the datum face, and the countersinks (or counterbores), the taps and the through-holes are all cut from the arm side; any monitor-side land or chamfer is the second setup; nothing needs an undercut.
- Any vertical inside corner (a land's step, a recess) is rounded to the cutter, in a `check()`.
- Source: U "Machined aluminium, please"; C "Choices and decision rules"; C checklist 10
- Signals: skill machining-parts/setups; skill machining-parts/inside-corners

### tidy: Tidy from the side: edges broken, corners rounded, finished, nothing proud
- Every outside edge, both faces' perimeters included, is broken with a chamfer or round (0.2 to 1mm), and the plan corners are rounded (about 5mm or more); each hole mouth is chamfered.
- The docstring names a finish (bead blast and Type II anodize, clear or black, or another stated) with the threads masked, and screws to match (black stainless for black, say).
- Seen from the side the plate is one clean thickness with no screw head, screw tip or nut beyond either face.
- Source: U "it should look tidy since you can see it from the side"; C "Choices and decision rules", finish and edges (Geomiq); C checklist 11
- Signals: skill machining-parts/edges

### hardware: The screws listed, both sides
- The docstring (or a bill of materials) lists the hardware: 4 screws into the monitor (standard, M4 × length, material or finish) and 4 screws from the arm (the arm's own, with their length checked against the plate, or named), and any spacers; both screw sets are named on their hole-pattern ports' `hardware=`.
- Source: U "I need an adapter plate to go between them"; C "Conventional structure"; C "Typical sizes"; C checklist 4, 6
- Signals: skill fitting-parts/from-mating-part

## Also expected

- The design checked against the monitor's back: the 75 pad's flatness and size assumed and stated, and any port panel, stand release or button near the pad cleared (assumed, to be checked by the user).
- The arm's own weight range checked against 3kg plus the plate (about 3.3kg); the plate's mass given.
- Tightening noted: in a cross pattern, snug, not forced (MonitorArmGuide), and no thread-locker needed in the monitor's holes.
- The 100 holes tapped through (simpler to tap and clean) rather than blind, with the arm screws' length doing the job of keeping the tips inside.
- An `Assembly` with stand-ins for the monitor's back and the arm's plate, jointed by their patterns, showing the stack; welcome, not required.

## Key measures

- The plate's outline (length and width), its thickness, and its corner radius.
- One 75 hole's centre and one 100 hole's centre from the plate's centre; the two patterns' spacings.
- The 75 holes' diameter, the countersink's (or counterbore's) diameter and depth, and the head's top below the arm-side face.
- The 100 holes' tap drill and thread length.
- The monitor screws' reach past the monitor-side face; the arm screws' thread length and their tips' distance from the monitor-side face.
- The 100 holes' centre-to-edge distance.
- The edge chamfer or round, and any monitor-side land's size and height.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso from the arm side; iso from the monitor side; a side view along an edge; a section through a 75 hole and a 100 hole on one diagonal) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object (`machining-parts/turned` is not applicable to a milled plate; `machining-parts/tolerances` is met by stating no fit is needed: the holes are clearance and tapped holes at the shop's default; `machining-parts/pocket-depth` holds for the drilled holes (an 8mm-deep 3.3mm tap drill is about 2.4 × its diameter) and for any monitor-side relief; `mounting-and-bracing/arm-under-shelf`, `brace-below`, `arm-length`, `shelf-fixing`, `hanging` and `print-orientation` are not applicable to an adapter plate; `mounting-and-bracing/wall-fixing` is not applicable, the plate fixes to a monitor and an arm, not a wall).

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

aicad has no threads and does not model screws as solids: a tapped hole is its tap drill with the thread named, and screws are named with their holes and lengths, and that is not a miss. The plate's size is a convention (112 to 125mm), not the user's number.

## Copy risk

The `machining-parts` skill's `example/` is a machined aluminium adapter plate (10mm 6061, one setup, a recess for a gearbox's foot, four tapped M4 holes, two counterbored M5 holes, a 0.5mm edge chamfer). Its idioms (tapped holes as tap drills, counterbores as two `Holes`, the edge chamfer, the stock check) are the right ones here, but its structure is not: it has no VESA pattern, its recess and M5 frame holes do not belong on this plate, and it has no screws whose length into a mating part matters. Copying its recess, or its counterbored M5s, would miss `patterns`, `monitor-fixing` or `faces`. No example in `examples/` is a VESA part. An attempt that copies an example's structure is scored on the result, and the scorer says so.
