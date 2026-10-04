# Step stool: the conventional design (the scorer's reference)

**Held out: never shown to an agent.** The must-haves for `task.md`'s two-step pine stool for children. Each comes from this task's `conventions.md` (cited as C, with its section, or its checklist line counted from the top: C Checklist 3 is the third `- [ ]` line) or from the user's own words (cited as U).

## Must-haves

### pieces: One part per piece, in an Assembly, in pine
- Each physical piece is its own `Part` in pine: the two sides (or four legs), the two treads, each rail or stretcher, and a back if there is one; an `Assembly` places them.
- Source: C Checklist 1; U "in pine"
- Signals: skill designing-an-object/pieces

### heights: The top step about 450mm up, two equal rises
- The top tread's top face is 405–495mm above the floor (about 450mm), measured.
- The lower tread's top face divides it into two rises equal within 2mm, each at most 250mm (EN 14183) and the first at least 152mm (ANSI A14.11).
- Source: U "a two-step stool ... with the top step about 450mm up"; C Checklist 2; C "Rules of thumb", height and rise
- Signals: skill designing-an-object/measured

### treads: Steps big enough to stand on, with no gap between them
- The top step is at least 300mm wide and 200mm deep; the lower step at least 250mm wide and 80mm deep (EN 14183 Table 2).
- Seen from above, the lower step meets or runs under the top step's front edge: no gap between them (EN 14183 clause 4.2).
- Source: C Checklist 3; C "Rules of thumb", step size

### feet-outside: The feet stand outside every tread
- Seen from above, the footprint of the feet (the outline round every point where the stool touches the floor) contains every tread's outline, so a child standing on any tread's edge stays over the base.
- The base is at least 0.1 × the height (45mm at 450mm) wider and deeper than the top step; the front feet are in front of the lower step's front edge; the rear feet are at least 24mm behind the top step's rear edge (EN 14183's β ≤ 87deg).
- The sides splay or taper outward (typical 3–10deg), or the base is otherwise that large. Straight vertical sides with the treads flush to their edges fail.
- Shown by a `check()` from the model's own coordinates (the feet's extent against each tread's), or by measures the scorer repeats.
- Source: U "It mustn't tip ... when they stand on the edge of a step"; C Checklist 4, 5; C "Rules of thumb", base against height and edge loading

### no-wobble: Rails tie the sides, the feet in one plane
- Rails, stretchers or a back panel join the two sides at the front and the back, under the treads, so the stool cannot rack.
- The four feet (or the two sides' bottom edges) lie in one plane: their lowest points are at the same height within 0.5mm.
- Source: U "It mustn't ... wobble"; C Checklist 6; C "Common beginner mistakes", racking

### housed-treads: Each tread housed in the sides, not hung on screws
- Each tread sits in a dado (housing) in each side, 1/3 to 1/2 of the side's thickness deep (6–9.5mm in 19mm pine), with glue and screws named; or it is tenoned through the side. The kit's `wood.dado` (or a written-out joint) makes it.
- No tread is butt-joined to a side with screws into its end grain alone; the build has no `bad-joinery` error.
- Source: C Checklist 7; C "Choices and decision rules", joinery for pine
- Signals: skill making-joints/shelf-housed; skill making-joints/depth-limit; code bad-joinery

### light-to-carry: Light, with a hand hold
- A hand hold is cut through the top tread or the sides: a slot about 25–40mm high and at least 100mm long (builders join two 25–40mm holes; NIOSH's adult optimum is 38 × 115mm; the 100mm floor is the reference's reading for a child's hand).
- The boards are about 19mm thick (1in nominal pine, 18–25mm), not heavier stock.
- The docstring states the stool's mass, measured on the model (`aicad measure`).
- Source: U "it should be light enough for them to move"; C Checklist 8; C "Rules of thumb", weight and hand hold

### child-safe-edges: Rounded edges and a non-slip surface
- The treads' exposed edges are rounded over (a fillet, typical 6mm: a 1/4in roundover; at least 3mm).
- The docstring names what makes the standing surfaces slip-resistant (an oil finish, a texture, or strips) and what is under the feet (rubber or felt pads, or none, with the reason).
- Source: U "so my kids can reach the bathroom sink"; C Checklist 9; C "Rules of thumb", edges and surfaces

### loads: The child's weight stated on each tread
- Each tread's top face is a port with `load="down"` (a payload: the child).
- The feet are a port, or ports, with `load="up"` (the floor).
- There is no `load-unsupported` warning left unexplained.
- Source: C Checklist 10
- Signals: skill designing-an-object/loads; code load-unsupported

## Also expected

- The splay angle and the base's extent recorded in the docstring with the EN 14183 rule they meet (C "Rules of thumb").
- Rails or supports under each tread's front and back edges, not only at the ends (C "Conventional structure").
- The grain of each tread running across the stool, side to side (C "Conventional structure"; a tread is a shelf between the sides).
- Clearance at the back of the lower step for a child's foot (ANSI A14.11 5.1.5, C "Rules of thumb", step size).
- A short statement that no finished standard covers a children's step stool, and which rules were used (C "What the standards cover").

## Key measures

- The top tread's height; the lower tread's height; the two rises.
- Each tread's width and depth.
- The feet's extent in x and y, against each tread's extent; the rear feet's distance behind the top step's rear edge.
- The splay angle of the sides.
- The dado depth against the side's thickness.
- The hand hold's length and height; the board thickness; the mass.
- The lowest points of the four feet.

## Scoring

Strict, as the slat bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer:
- reads the code;
- runs `aicad test` on the project, builds it and reads every diagnostic;
- renders it: iso, front, side, a top view showing the treads over the feet, and a section through a tread's housing;
- measures every number above with `aicad measure`.

A session is **yes** only if:
1. it builds with no `error` and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Name each miss with its must-have or its Check item's full id, and classify it:
- **language:** aicad cannot express it;
- **guidance:** a skill, the README or an example was silent or misleading;
- **author:** expressible, and the guidance was clear.

Hardware aicad's catalog lacks (wood screws, rubber feet) may be named in a bill of materials, with the holes it needs modelled or stated, as the bed's reference allows ("the closest honest design"). That is not a miss.

Rulings given in advance:
- `feet-outside` is the user's own worry, so it is read strictly: one tread corner outside the feet's footprint is a no.
- Splayed sides are the convention, but straight sides on a base wide and deep enough by the EN 14183 rule (outrigger feet, a wider bottom rail) also pass `feet-outside`.
- A tread through-tenoned or sliding-dovetailed into the sides passes `housed-treads`; pocket screws with supports under the tread and no housing do not.
- `making-joints/corner-joint` applies to the stool's rail-to-side corners only where they form a box or carcass corner; a rail housed or tenoned into a side is a named joint.
- **Near the examples.** `examples/bookshelf` houses pine shelves in dadoes in two upright sides, which is this stool's tread joint. Lifting the joint is fine, but a bookcase's vertical sides with the treads flush to them fail `feet-outside`, and the bookshelf answers none of `heights`, `treads`, `light-to-carry` or `child-safe-edges`.
