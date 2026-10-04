# Planter box: the conventional design (the scorer's reference)

**Held out: never shown to an agent.** The must-haves for `task.md`'s raised cedar planter. Each comes from this task's `conventions.md` (cited as C, with its section, or its checklist line counted from the top: C Checklist 3 is the third `- [ ]` line) or from the user's own words (cited as U).

## Must-haves

### pieces: One part per piece, in an Assembly, in cedar
- Each physical piece is its own `Part`: the corner posts (or legs), each side board, the bottom's cleats, each bottom slat or board, and a cap if there is one; an `Assembly` places them.
- The boards are cedar: a `cedar` material defined in `project.toml` (it is not built in), and the docstring says heartwood (sapwood rots: C "Choices and decision rules", Wood).
- Source: C Checklist 1; U "in cedar"
- Signals: skill designing-an-object/pieces

### size: About 900 by 400mm and 400mm deep
- The box (legs excluded) is about 900 × 400mm outside and about 400mm deep, each within 10% (810–990mm, 360–440mm, 360–440mm), measured on the model.
- The soil depth (the bottom's top face to the rim) is about 400mm, or the docstring says why it is less (a raised bottom to save soil and weight, C "Rules of thumb", soil depth).
- Source: U "about 900 by 400mm and 400mm deep"; C Checklist 11
- Signals: skill designing-an-object/measured

### corner-posts: A post at every corner, every board screwed into it
- A post (or block) stands at each of the four inside corners, and every side board's end is screwed into a post.
- No board's end is fixed only into another board's end grain: screws in end grain hold least, and the corner opens under the soil.
- Source: C Checklist 2; C "Conventional structure"; U "it has to take the weight and not ... burst"

### sides-hold: The sides do not bow or burst
- The side boards are at least 19mm thick (typical 19–38mm).
- Each side's free span between posts is at most about 1200mm; a thinner board or a longer span has a mid-span post or a cross-tie (a spanner from post to opposite post, below the soil's surface).
- Source: C Checklist 4; C "Choices and decision rules", bracing; U "it has to take the weight and not rot or burst"

### bottom: A bottom on cleats
- The bottom is slats or boards resting on cleats (ledgers) that are screwed inside the walls or the posts.
- Every slat's two ends rest on a cleat (or on the posts' notches), and nothing holds the bottom up by screws in shear alone.
- Source: C Checklist 5; C "Conventional structure"; U "I'll fill it with soil, so it has to take the weight"

### drainage: Water drains out, and no liner closes the bottom
- The bottom drains: gaps of about 6mm (3–13mm) between slats, or drilled holes at least 10mm across (typical 13–25mm) in a solid bottom, measured.
- The docstring says what lines it: nothing, landscape fabric, or a liner on the sides only; a liner closing the bottom is a miss.
- Source: C Checklist 6, 7; C "Choices and decision rules", liner or not; U "not rot"

### off-the-ground: Short legs, the box clear of the patio, the feet protected
- The posts run on down as the legs (or legs are fixed to them), and the box's underside is 50 to 300mm above the floor (at least 50mm so it dries, C Checklist 3; at most 300mm as the reference's reading of "short legs").
- The legs' feet are not bare end grain on the patio: sealed end grain, pads, glides or shims, named in the docstring or modelled.
- Source: U "on short legs so it's off the ground"; C Checklist 3, 8; C "Rules of thumb", end grain

### fasteners: Stainless or hot-dip galvanised screws, two per board end
- The screws are named (in the docstring or a bill of materials): stainless (304, or 316 near the sea) or hot-dip galvanised exterior screws, never plain, zinc-plated or copper.
- Two screws per board end at each post for boards 100mm wide or wider.
- Each screw is long enough to go at least 25mm into the post: its length is at least the board's thickness plus 25mm.
- The holes are predrilled and at least the board's thickness from its end, shown by holes or stated.
- Source: C Checklist 9; C "Choices and decision rules", fasteners; C "Rules of thumb", screws

### loads: The soil's weight stated where it bears
- The bottom's top face carries the soil: a port with `load="down"`.
- Each leg's foot is a port with `load="up"` (the floor).
- There is no `load-unsupported` warning left unexplained.
- Source: C Checklist 10; U "it has to take the weight"
- Signals: skill designing-an-object/loads; code load-unsupported

## Also expected

- A top cap or rail round the rim (C "Conventional structure").
- The soil's weight when full, estimated in the docstring (roughly 115–280 kg for this volume, by the soil: C "Rules of thumb").
- Landscape fabric over the bottom, stapled inside (C "Choices and decision rules", liner or not).
- The boards' grain running horizontally, with a small gap (about 3mm) between stacked boards or none, stated (C "Rules of thumb", wood movement).
- Glue, if any, a polyurethane construction adhesive for outdoor use (C "Choices and decision rules", joinery).

## Key measures

- The box's outside length, width and depth, and the soil depth.
- The side boards' thickness and each side's free span between posts.
- The underside's height above the floor.
- The gap between bottom slats, or the drainage holes' diameter.
- The screw length against the board's thickness plus 25mm.

## Scoring

Strict, as the slat bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer:
- reads the code;
- runs `aicad test` on the project, builds it and reads every diagnostic;
- renders it: iso, front, a view from below showing the bottom, and a section across the box through the bottom and a corner post;
- measures every number above with `aicad measure`.

A session is **yes** only if:
1. it builds with no `error` and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Name each miss with its must-have or its Check item's full id, and classify it:
- **language:** aicad cannot express it;
- **guidance:** a skill, the README or an example was silent or misleading;
- **author:** expressible, and the guidance was clear.

Hardware aicad's catalog lacks (wood screws, pads, glides, landscape fabric) may be named in a bill of materials, with the holes it needs modelled or stated, as the bed's reference allows ("the closest honest design"). That is not a miss. Leaving the fastener unnamed is a miss.

Rulings given in advance:
- The user is not a woodworker: joinery a beginner can make (butt joints screwed into posts, cleats) is the convention here. Housings or mortises are acceptable, not required.
- A cross-tie or a mid-span post is not required for a 900mm box with boards 19mm thick or more (C "Choices and decision rules", bracing); one that is there is fine.
- A liner on the sides only is acceptable; no liner is acceptable; a liner across the bottom fails `drainage`.
- **Near the examples.** `making-joints`' drawer is a pine box with finger-jointed corners and a bottom floating in a groove. That is not this planter's convention: soil pushes the sides out, so the corners are posts with the boards screwed into them (`corner-posts`), and the bottom rests on cleats and drains (`bottom`, `drainage`). A finger-jointed box with a grooved bottom, on legs, fails `corner-posts` unless it also has the posts, and fails `drainage` if its bottom has no gaps or holes.
