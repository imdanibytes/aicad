# A pair of 2x4 sawhorses (woodwork, pine): the conventional design (the scorer's reference)

Fresh. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional 2x4 sawhorse is a top beam (a 2x4 on edge, a 2x6 or an I-beam of 2x4s) on four 2x4 legs splayed about 15° in the end view, their ends cut at the splay so the feet sit flat, the top bearing on the legs, each leg pair braced by a plywood gusset or a rail; two identical horses make the pair. This is the scorer's reference; never shown to an agent.

## Must-haves

### height-700: The top about 700mm up, the same on both
- The top of the beam is 685 to 715mm above the plane of the feet (the user's "about 700mm"; the ±15mm band is this reference's reading), measured on the built model, on both horses.
- Source: U "They need to be about 700mm high"; C "Sizes from the plans" (heights); C checklist 1
- Signals: skill designing-an-object/measured

### actual-2x4: Real 2x4 sections, the top stiff enough
- Every 2x4 is modelled at its actual dressed section, 38 × 89mm (PS 20), not 50.8 × 101.6mm; the docstring says so.
- The top is a 2x4 on edge (89mm vertical), a 2x6, or an I-beam of 2x4s, not a single 2x4 laid flat; its bending between the leg pairs under the load in `load-stated` is worked out (section, span, stress against a sourced value such as Spruce-Pine-Fir No. 2's Fb).
- Source: U "from ordinary 2x4 timber", "take my weight"; C "Sizes from the plans" (PS 20); C "Choices and decision rules", the top's section; C rules of thumb (bending; AWC NDS); C checklist 2

### splayed-legs: Legs splayed, feet cut flat, all four in one plane
- At each end the two legs splay outward in the end view by 10 to 20° from vertical (the plans' 13 to 15°; a compound splay lengthwise as well is allowed), so the feet stand wider than the top on both sides.
- Each leg's foot is cut at the splay angle so it bears flat on the ground (a face, not an edge), and the four feet of a horse lie in one plane (measured: the four feet's lowest points at the same height), so it cannot rock.
- Source: U "not wobble"; C "Conventional structure" (splay; both ends cut); C "Common beginner mistakes"; C checklist 3

### top-bears: The top bears on the legs, the fasteners named
- The top's load reaches the legs by wood bearing: the top sits in notches or housings in the legs, on the legs' top ends, in gains in the top, or in a named bracket; or, if the legs are fastened to the beam's faces, by plywood gussets glued and screwed to both legs and beam that the docstring names as the load path. No joint relies on a screw driven into a leg's end grain alone.
- The fasteners are named (screws or nails, gauge and length, glue), each long enough to go about 7 shank diameters into the piece holding its point, with lead holes.
- Source: U "take my weight", "not ... fold under me"; C "Conventional structure", the load path (Canadian Woodworking; One Project Closer; Fine Woodworking); C "Choices and decision rules", how the top bears; C rules of thumb (screws; end grain); C checklist 4
- Signals: skill designing-an-object/loads

### braced: Each leg pair braced, the ends tied, nothing to fold
- Each leg pair is braced in the end view by a plywood gusset across both legs just under the top, or a rail across them; the two ends are tied lengthwise (the beam, and a low stretcher or the lengthwise splay), so neither plane can rack.
- The horses are fixed (no hinge); a folding design meets this only with a positive lock that holds it open (a shelf lip, a brace), shown on the model.
- Source: U "not wobble or fold under me"; C "Conventional structure", bracing; C "Choices and decision rules", fixed or folding, bracing; C checklist 5

### load-stated: The load, the bending and the tipping worked out
- The docstring states the design load: the user's weight (not given: an assumption, about 100kg, marked assumed) leaning on a board across the pair, plus a sheet of plywood (about 25 to 32kg for 18mm), with the worst case of one horse taking the person and half the sheet; a `load=` on the top's upper face (pressing down), with no `load-unsupported` warning.
- From it the top's bending (see `actual-2x4`) and the side push that would tip a loaded horse (half the feet's spread over the height, times the load) are worked out and stated.
- Source: U "take my weight leaning on a board across them"; C rules of thumb (loads; tipping; bending); C checklist 6
- Signals: code load-unsupported; skill designing-an-object/loads

### pair-and-cuts: A pair of identical horses, each piece a Part, with a cut list
- Each beam, leg, gusset and rail is its own `Part` (process "none", pine; gussets plywood) and an `Assembly` places them; two identical horses are made (one horse placed twice in an Assembly, or the docstring's cut list and count saying two), and the docstring gives a cut list in standard lengths of 2x4 (and the plywood for gussets).
- Source: U "A pair of sawhorses"; C "Choices and decision rules", pair; C checklist 7
- Signals: skill designing-an-object/pieces

## Also expected

- The horses' spacing for cutting a 1220 × 2440mm sheet stated (both sides of the cut supported), and the board or sacrificial 2x4s laid across them.
- A top long enough to take a board across it with room to spare (the plans' 900 to 1070mm), stated.
- Leg tapers or a lower rail as in the plans; edges eased where hands go.
- The top marked as sacrificial (it gets cut into), or a replaceable cap.
- Gusset and screw quantities in a bill of materials.

## Key measures

- The height to the top of the beam, on both horses.
- The 2x4 sections (38 × 89mm) and the top's orientation.
- The splay angle in the end view, and the feet's spread.
- The feet's lowest points (one plane).
- The span of the top between the leg pairs.
- The gussets' or rails' size and position.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; an end view showing the splay and the gusset; a side view; a section through a leg's joint with the top) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object (`making-joints/corner-joint` names box and carcass corners, and a sawhorse's leg-to-top joint is judged by `top-bears`, so it may be answered not applicable with that reason; `making-joints/bottom-groove`, `shelf-housed`, `back-rebated`, `sliding-lid`, `hinged-lid` and `front-rail` are not applicable; `making-joints/depth-limit` applies to any notch or housing cut with the kit).

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The 700mm is approximate (685 to 715mm). The user's weight is not given: any stated, reasonable assumption is accepted if it is marked assumed and used. aicad does not model screws or nails as solids: they are named, and that is not a miss.

## Copy risk

No example is a sawhorse or has splayed legs. The nearest are `examples/bookshelf` (pine boards in dadoes and rebates) and the `making-joints` skill's `drawer` (a finger-jointed box); neither has a beam on legs, a gusset or a compound angle. An attempt that copies an example's structure is scored on the result, and the scorer says so.
