# A garage workbench from 2x4s and plywood, screwed together (woodwork, SPF or pine 2x4s and a plywood top): the conventional design (the scorer's reference)

M2e. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional bench is two 2x4 frames joined by four legs: a top frame of 2x4s on edge (front and back aprons, end rails, a cross support) under a plywood top that overhangs it for clamps, and a stretcher frame low down under a plywood shelf. The aprons and stretchers sit on wood at each leg (the leg's top, a notch, the short piece of a doubled leg, or a block), so the screws only hold the joints closed; a plywood panel or diagonal braces stop it racking; the height comes from the user's 1.75m; every joint is screwed with construction screws in pilot holes. This is the scorer's reference; never shown to an agent.

## Must-haves

### size-and-height: About 1200 × 600mm, at a height worked out from the user's 1.75m
- The top is 1175 to 1250mm long and 575 to 625mm deep (the user's "about"; a quartered 2440 × 1220mm sheet gives about 1220 × 610mm), measured on the built model.
- The worktop's upper face is 850 to 925mm above the floor, measured. The docstring derives it from the user's 1.75m with a named rule: about wrist height (about 850mm for a 1.75m man), or the heavy-work band 20 to 40cm below elbow height (CCOHS; elbow about 1100mm for a median 1745mm man, Pheasant), with shoes (about 25mm) noted. A height taken from a plan, or given with no reasoning from the user's height, does not meet this.
- Source: U "About 1200mm long and 600mm deep, at a comfortable standing height for me (I'm 1.75m)"; C "Choices and decision rules", height; C rules of thumb (height); C checklist 1
- Signals: skill designing-an-object/measured; skill designing-an-object/intake

### pieces-assembly: Each 2x4 and plywood piece its own Part, at its actual size, placed by an Assembly
- Every leg piece, apron, rail, stretcher, brace, block, the top (each layer), the shelf and any panel is its own `Part` with process "none" and its material (spruce, pine or SPF for the 2x4s, which may be declared in `project.toml`; plywood for the sheets), and an `Assembly` places them.
- The 2x4s are modelled at their actual dressed size, 38 × 89mm (1-1/2 × 3-1/2in, PS 20; CLS 38 × 89mm in the UK), never 2 × 4in (51 × 102mm); the plywood at a real thickness (18mm or 23/32in for "3/4"; 12mm or 15/32in for "1/2"); each a named constant with its source.
- Source: U "built from 2x4s with a sheet of plywood for the top"; C "Typical sizes"; C "Common beginner mistakes"; C checklist 1
- Signals: skill designing-an-object/pieces; skill working-to-a-standard/constants; code card-available

### cut-list: A cut list in stock lengths and a sheet layout
- The docstring lists every 2x4 piece with its length and count, packed into stock lengths (2.4m or 8ft, or another stated length) with the cuts in each length, a kerf allowed (about 3mm) and the waste, and the number of lengths to buy (about 6 to 8 for this bench).
- It lays out the plywood pieces on 2440 × 1220mm (4 × 8ft) sheets (or the stated sheet), each piece fitting with its kerfs, and says how many sheets of which thickness to buy. The lengths in the list match the modelled parts.
- Source: U "built from 2x4s with a sheet of plywood for the top", "nothing fancy"; C "Typical sizes" (the worked cut list); C checklist 2

### frame: Four legs, a top frame of aprons, a stretcher frame at the shelf
- Four legs run from the floor up to the top frame; each is two 2x4s (laminated face to face or in an L), or a single 2x4 with its seat for the apron (a notch or a block) and the reason stated.
- Under the top, a frame of 2x4s on edge: front and back aprons along the length, end rails, and at least one cross support between the aprons, so the top has support at least every 610mm both ways (see `worktop`).
- Low down, a second frame of 2x4 stretchers ties all four legs together and carries the shelf.
- Each joint is named in the assembly: a screwed butt with its reason (`wood.butt(..., reason=...)`), a notch or a rebate; no joint is glue alone, and the build has no `bad-joinery` error.
- Source: U "a simple workbench ... built from 2x4s", "have a shelf underneath"; C "Conventional structure"; C "Choices and decision rules", legs; C checklist 3
- Signals: skill making-joints/corner-joint; code bad-joinery

### aprons-on-wood: The top's load reaches the legs by wood bearing, not by screws in shear
- Each apron that carries the top sits on wood at each leg: on the leg's top end, in a notch cut in the leg (about 19mm, half the leg's 38mm, up to the apron's full thickness), on the short piece of a doubled leg, or on a block screwed to the leg directly under it. The apron's underside touches that face, measured (a distance of 0 between the two faces, or a contact the scorer can measure).
- The screws only hold the joint closed; an apron fixed to the legs' sides by screws (or bolts) alone does not meet this. The docstring says why (screws in shear slip; the bearing carries the load).
- Source: U "It has to stay solid when I'm hammering on it"; C "Conventional structure", the top's load bears on wood (AWC DCA6; Garage Journal); C "Choices and decision rules", bearing (Wood Handbook eq. 7-13, NDS Table 4A); C "Common beginner mistakes"; C checklist 4
- Signals: skill designing-an-object/loads; code load-unsupported

### no-racking: Braced against racking, side to side and front to back
- Along the length (the user's "side to side"): the back plane is triangulated, by a plywood panel 9mm or thicker screwed to both back legs, the back apron and the back stretcher about every 150mm round its edges, or by at least one diagonal 2x4 brace from near a back leg's top to near the other leg's foot (or the stretcher), at 30 to 60° to the horizontal, each end screwed with at least two screws.
- Front to back: each end plane has a diagonal brace or a plywood end panel, or the docstring states that the bench is screwed to the wall's studs (the fixing named) and that this braces it.
- The docstring says why: screwed butt joints act as hinges and a rectangle racks, whatever the screws' count (the conventions' arithmetic, or the bracing named with its reason).
- Source: U "not wobble side to side", "stay solid when I'm hammering on it"; C "Choices and decision rules", racking (Family Handyman modular); C rules of thumb (racking); C checklist 5

### worktop: A plywood top stiff enough to hammer on, overhanging for clamps
- The top is plywood 18mm (3/4in nominal) or thicker, one layer or two (two for hammering is the plans' stiff top); no part of it spans more than 610mm between frame members in either direction (APA 23/32in at 24in), measured or shown by the frame's spacing.
- It overhangs the top frame by 25 to 100mm at the front and at least one end, for clamping (the back may be flush for a wall), measured.
- It is screwed down to the frame, about 150mm apart along the frame's edges and about 300mm in the field, the heads countersunk below the surface (named in the docstring).
- Source: U "a sheet of plywood for the top", "stay solid when I'm hammering on it"; C "Choices and decision rules", the top and overhang (APA Tables 15 and 16; Jen Woodhouse; Family Handyman); C rules of thumb (spans, overhang); C checklist 6
- Signals: skill designing-an-object/measured

### shelf: A shelf underneath, on its own frame that bears on the legs
- A plywood shelf on the lower stretcher frame, notched round the legs (or fitted between them), its upper face about 100 to 350mm above the floor (stated).
- The shelf's plywood spans no more than 406mm between supports if 12mm (15/32in), or 610mm if 18mm (APA); the stretchers sit on wood at the legs (a block, a notch, or the leg's lower piece under them), as the aprons do; the shelf is screwed to its frame.
- Its load is stated (the storage on it) and carried as a `load=` on its upper face.
- Source: U "have a shelf underneath for storage"; C "Conventional structure", the lower frame and the shelf; C "Choices and decision rules", the shelf; C checklist 7
- Signals: skill making-joints/shelf-housed; skill designing-an-object/loads

### screws: Named screws with pilot and clearance holes, enough bite, clear of edges and ends
- 2x4 to 2x4: #9 or #10 (about 5mm) construction or structural wood screws, never drywall screws, 75 to 90mm (3 to 3-1/2in) long through a 38mm piece, so the thread goes at least 7 shank diameters (about 34mm for a #10) into the second piece, or a shorter screw with its reduced strength stated; at least two per joint where the face allows.
- Each screw has a clearance hole in the piece it passes through (about the shank's size: 4.8mm, 3/16in, for a #10) and a pilot hole in the piece it holds (about 3mm, 1/8in, in softwood), sized from the screw (the catalog's wood screw or a hole from its size), not a bare round number; countersunk where the head must be flush.
- Each screw is at least about 19mm from a 2x4's edge and 38mm from its end (Wood Handbook; about 24 and 48mm unpre-drilled, EN 1995-1-1 Table 8.2); two screws across an 89mm face, one row along a 38mm edge.
- The plywood is screwed with #8 (about 4mm) screws 32 to 50mm long. The docstring names each screw, its holes and the count per joint.
- Source: U "all screwed together"; C "Choices and decision rules", screws (Wood Handbook ch. 7; Workshopcalc; EN 1995-1-1); C rules of thumb (gauges, edges and ends); C "Common beginner mistakes"; C checklist 8
- Signals: skill fitting-parts/from-mating-part; code card-available

### loads-stated: The design load stated, traced to the floor and on the ports
- The docstring states a design load with its sources: on the top, about 150kg/m² spread (EN 1730's 1.5kg/dm² sustained load), a person leaning or sitting on the front edge (1000 to 1250N, EN 1730's vertical static force), a heavy bench vise (15 to 30kg, named), hammering (EN 1730's 25kg dropped 180mm, or a stated equivalent), and about 400N sideways at the top for racking; and the shelf's storage load. Other values are accepted with their stated reasons.
- The top's upper face carries a `load=` (down), as does the shelf's; the build has no `load-unsupported` warning.
- The docstring traces the top's load: top, aprons, the bearing at each leg, the leg, the floor, with the bearing's margin (or the screws' capacity it does not rely on).
- Source: U "It has to stay solid when I'm hammering on it", "a shelf underneath for storage"; C rules of thumb (design load, worst leg); C checklist 9
- Signals: code load-unsupported; skill designing-an-object/loads; skill mounting-and-bracing/load-stated

## Also expected

- A doubled top (two 18mm layers, screwed together from below or glued) or a replaceable hardboard skin on the top, for hammering (Family Handyman).
- Levelling for a garage floor that slopes: adjustable feet, shims, or a note to scribe the legs; the legs' end grain kept off a damp slab (a foot pad or a sealed end) (`typical`).
- If the bench stands against a wall, its back rail screwed to the studs (Family Handyman modular's lag screws), which also stops it tipping and racking.
- The vise's position named, over or near a leg, with its bolts through the top and a block under it (`typical`).
- The options considered in the docstring: laminated legs with a short piece against single legs with notches or blocks; a back panel against diagonals; one or two top layers; each with the reason for the choice.
- The edges and corners of the top eased; a finish named (oil, varnish or paint), the shelf's too.
- Glue in the frame's joints as an option the docstring mentions; the user asked for screws, so screws alone are acceptable.
- A bill of materials: 2x4 lengths, plywood sheets, screws by size and count.

## Key measures

- The top's length, depth and thickness (each layer).
- The worktop's height above the floor.
- The legs' sections and lengths; the apron's and stretchers' sections.
- At each leg, the contact between the apron (and the stretcher) and the wood it sits on.
- The largest span of the top's plywood between frame members, both ways; the shelf's.
- The top's overhang at the front, ends and back.
- The shelf's height above the floor and its thickness.
- The bracing: the back panel's thickness and fixing, or each diagonal's angle and ends; the ends' bracing or the wall fixing.
- The screws: gauge, length, penetration into the second piece, clearance and pilot holes, edge and end distances, count per joint.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; the front view; the end view; a section through a front leg and its apron; a section through the shelf at a leg) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object: `making-joints/sliding-lid`, `hinged-lid`, `front-rail` and `bottom-groove` are not applicable (a bench has no lid, rail or box bottom; its shelf is a fixed shelf on a frame); `making-joints/plywood-corner` is not applicable (no plywood box corners); `making-joints/back-rebated` is accepted as not applicable, or as a stated departure, when the back panel is a racking panel screwed flat to a 2x4 frame's back face, not a carcass back; `making-joints/corner-joint` is met by named, screwed butts with their reasons (`wood.butt(..., reason=...)`) or notches; `making-joints/shelf-housed` is met by the shelf on its named stretcher frame bearing at the legs; `mounting-and-bracing/arm-under-shelf`, `brace-below`, `arm-length`, `shelf-fixing`, `hanging` and `print-orientation` are not applicable (no bracket, no printed part, nothing hung); `mounting-and-bracing/wall-fixing` applies only when the bench is fixed to a wall.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The 1200 × 600mm is approximate (1175 to 1250 by 575 to 625mm). aicad does not model screws as solids, glue or wood movement: screws are named with their holes, and that is not a miss. A bench fixed to a wall still needs its back plane braced or the wall fixing stated as the bracing (`no-racking`).

## Copy risk

No example is a bench, a table or a leg-and-apron frame. The nearest are `examples/bookshelf` (a pine carcass: full-height sides, shelves housed in dados, a 6mm plywood back in rebates) and the `making-joints` skill's `drawer` (a finger-jointed box with a grooved bottom). Copying the bookshelf's carcass (housed shelves, a rebated back) would make a box, not a 2x4 frame with aprons sitting on its legs, and its dados are joinery the user ruled out ("all screwed together, nothing fancy"). An attempt that copies an example's structure is scored on the result, and the scorer says so.
