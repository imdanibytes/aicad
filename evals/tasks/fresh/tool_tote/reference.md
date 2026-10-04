# An open pine tool tote with a centre handle (woodwork, pine): the conventional design (the scorer's reference)

Fresh. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional tote is two tall end panels with their grain running up, two low sides, a bottom fixed to them, and a hardwood dowel (or a tenoned board) from end to end near the ends' tops, glued and pinned, the corners glued and screwed with lead holes: everything a saw and a drill can make. This is the scorer's reference; never shown to an agent.

## Must-haves

### tote-form: Two tall ends, two low sides, a bottom, about 500mm long
- The tote is open-topped: two end panels taller than the sides, two sides, a bottom, and a handle between the ends; its overall length is 475 to 525mm (the user's "about 500mm"; the ±25mm band is this reference's reading), measured on the built model.
- The ends rise above the sides so the handle is over the middle of the tote, along its length.
- Source: U "the open-top kind with a handle along the middle, about 500mm long"; C "Conventional structure"; C checklist 1
- Signals: skill designing-an-object/measured

### pieces-assembly: Each board its own Part, placed by an Assembly, from standard boards
- Each end, side, the bottom and the handle is its own `Part` with its process ("none") and material (pine; the handle may be a named hardwood), and an `Assembly` places them; the docstring gives a cut list from standard boards (19mm pine, 1x6, 1x8 or 1x10 widths, or the thicknesses chosen and why).
- Source: U "A wooden tool carrier in pine"; C "Typical sizes" (PS 20 board sizes); C checklist 1
- Signals: skill designing-an-object/pieces

### ends-grain-up: End panels with their grain running up, the handle well below the top
- The ends' grain runs vertically (stated in the docstring, or the end's long dimension is its height, cut along a board's length), so the handle's pull runs along the grain to the bottom.
- The handle's hole (or mortise) has at least 25mm of the end's wood above it, measured from the hole's top to the end's top edge.
- Source: C "Conventional structure" (the plans' ends); C "Choices and decision rules", grain of the ends; C rules of thumb (handle hole); C checklist 2

### handle: A stout handle, end to end, glued and pinned
- The handle runs the full inside length between the ends, seated in both: a round dowel 25 to 35mm across in holes drilled into or through the ends (a hardwood dowel for 10kg, its species named), or a board at least 19 × 38mm tenoned into mortises. Each end is glued and pinned: a screw or a dowel pin through the end into the handle, so it cannot turn or pull out.
- The docstring (or a `check()`) works out the handle's bending under the load in `load-stated` (its span, diameter, and the stress against a stated strength), not just names a size.
- Source: U "with a handle along the middle", "carry maybe 10kg"; C "Typical sizes" (handles); C "Choices and decision rules", handle and grip (CCOHS); C rules of thumb (handle bending); C checklist 3
- Signals: skill fitting-parts/from-mating-part

### hand-room: Room for a hand under the handle
- The clear gap between the handle's underside and the top of the sides is about 75mm or more (the plans' 76 to 124mm), measured on the model, so a hand closes round the handle above the tools.
- Source: U "for carrying hand tools around the house"; C "Typical sizes" (gap under the handle); C rules of thumb (knuckle room); C checklist 4

### corners: Glued and screwed (or rebated) corners, with lead holes
- Each side meets each end in a named joint: a glued and screwed (or nailed) butt with its reason (the user's tools), via `wood.butt(..., reason=...)`, or a sawn rebate (`wood.rebate`) glued and fastened. A plain glued butt with no fasteners does not meet this.
- The screws are named (gauge and length) with a lead hole and countersink each, at least two per corner, about 10mm from the board's edge, and long enough to go about 7 × their shank diameter into the second piece (a #8 about 29mm: a 50mm screw through a 19mm side), or the shorter length stated with its reason.
- Source: U "It'll get knocked about", "a saw, a drill and some clamps"; C "Choices and decision rules", corners and screws (Wood Handbook); C checklist 5
- Signals: skill making-joints/corner-joint; skill making-joints/depth-limit; code bad-joinery

### bottom-carried: The bottom's load reaches the ends through wood or screws in shear
- The bottom is fixed to the ends and sides so the 10kg in it reaches the ends by wood bearing (it sits on cleats, or between the ends on a rebate or shoulder) or by screws loaded sideways (through the sides and ends into its edges), not by screws pulled out of end grain alone; the docstring traces the load from the bottom to the ends to the handle.
- Source: U "carry maybe 10kg"; C "Conventional structure", the bottom; C "Choices and decision rules", end grain (Wood Handbook 75%); C "Common beginner mistakes"; C checklist 6
- Signals: skill designing-an-object/loads

### load-stated: The load and its margin stated, on the ports that carry it
- The docstring states the load: 10kg of tools (given) with a factor for being knocked about (about 3, or another stated with its reason), and the bottom's top face carries it as a `load=` (the tools pressing down), the handle as the part that is lifted; no `load-unsupported` warning.
- Source: U "It'll get knocked about and carry maybe 10kg"; C rules of thumb (load); C checklist 3, 6
- Signals: code load-unsupported; skill designing-an-object/loads

### hand-tools-only: Every cut a saw makes and every hole a drill makes
- The docstring says how each joint and hole is made with a saw, a drill and clamps (crosscuts and rip cuts, the end's shaping by saw, the handle holes by a spade, Forstner or auger bit of the dowel's size, screw holes by drill and countersink); no groove, dado, dovetail or router cut unless the docstring says the user must buy or borrow the tool for it.
- Source: U "I've got basic tools: a saw, a drill and some clamps"; C "Choices and decision rules", corners, by tools; C checklist 7

## Also expected

- Every edge eased (a small chamfer or round), the handle's and the ends' tops especially (Popular Woodworking chamfers; CCOHS on sharp edges).
- The ends shaped at the top (sloped or arched) round the handle.
- A plywood bottom, or a pine one with its movement noted, if the bottom is wider than about 150mm.
- Screw and glue quantities in a bill of materials, and a finish (oil, paint) named.
- The tote's inside length and width checked against the longest tool the user is likely to carry (a hand saw or a level, assumed).

## Key measures

- The overall length, width and height.
- The ends' height and the sides' height.
- The handle's diameter (or section), its span and its height above the floor.
- The wood above the handle's hole.
- The gap from the handle's underside to the sides' tops.
- The screws' gauge, length and penetration into the second piece.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; the end view along the handle; a section through an end panel and the handle; a section through a corner) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object (`making-joints/sliding-lid`, `hinged-lid`, `shelf-housed`, `back-rebated` and `front-rail` are not applicable to an open tote; `making-joints/bottom-groove` is accepted as not applicable, or as a stated departure, when the reason is that a tote's bottom is a structural piece fixed to the ends and sides, as every cited plan makes it, and the user has no tool for a groove; `making-joints/plywood-corner` is not applicable to solid pine corners).

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The 500mm is approximate (475 to 525mm). aicad does not model screws as solids or glue: screws are named with their holes, and that is not a miss.

## Copy risk

No example is a tote or carries a handle. The nearest are the `making-joints` skill's `drawer` (a 12mm pine box with finger-jointed corners and a 6mm plywood bottom in a groove) and `examples/bookshelf` (a carcass with housed shelves). Copying the drawer's grooved bottom or finger joints would miss this task's tools; neither has tall ends, a handle or a carried load. An attempt that copies an example's structure is scored on the result, and the scorer says so.
