---
name: making-joints
description: Use when two wooden boards meet, in a box, a drawer, a frame, a table, a carcass, a bookcase or a cabinet, in solid wood, plywood or MDF: which joint goes where, and how to cut it with the wood kit (wood.finger_joint, rebate, dado, groove, mitre, butt, dovetail for a drawer's corners, mortise_tenon for a rail into a leg (routed, drawbored or wedged; tenons_meet where two meet in a leg), and butt_hinge for a hinged lid), and how solid wood's grain and seasonal movement shape it.
---

# Making joints

Where two boards meet, a woodworker cuts a named joint: end grain does not
glue, so every corner convention exists to put long grain against long grain
or to lock the boards together. A model whose boards only touch is a
beginner's model, however well it builds.

## Check

- [ ] corner-joint: Every corner of a box or carcass is a named kit joint other than a plain butt (finger_joint, rebate, mitre, or one written out); a wood.butt carries a reason.
- [ ] plywood-corner: In plywood, each corner is a rebate (or a lock mitre) unless the kit call's reason says why not.
- [ ] bottom-groove: A box's or drawer's bottom sits in a groove in all four walls (wood.groove on each), and is not glued.
- [ ] shelf-housed: Every fixed shelf sits in a dado in each side (wood.dado) or on a named support; a carcass bottom that carries the load (the lowest jar or book shelf) is a fixed shelf: in a dado, the sides running at least 10mm past it (a skirt or plinth, typical), never in an end rebate (a rebate at the sides' ends is for a top, or a bottom that carries nothing).
- [ ] back-rebated: A carcass back sits in rebates (wood.rebate) or a groove in the sides.
- [ ] depth-limit: No groove, dado or rebate is deeper than the kit allows (a dado or groove half the board, a rebate two thirds): the build has no bad-joinery error.
- [ ] sliding-lid: For a sliding lid: it runs in grooves in exactly three walls, the fourth wall's top is at or below the grooves' bottom, and its tongue is 0.2 to 0.5mm thinner than its groove, measured: a gap() from each of the lid's faces to a grooved wall's inside face (0.1 to 0.25mm each), not constant arithmetic. Not applicable to a hinged lid, or without a lid.
- [ ] hinged-lid: For a hinged lid: its butt hinges (wood.butt_hinge, or written out) have one leaf mortised into the back wall's top edge and the other into the lid's underside, each mortise open through the back's outside face (measured: its bbox reaches that face), the leaf no wider than the edge, the knuckle its radius behind the back face on the joint line, each hinge about one hinge length in from its end; no leaf is screwed into the lid's plywood edge; a lid stay is named (a soft-close or safety stay on a toy box or chest). Not applicable to a sliding lid, or without a lid.
- [ ] front-rail: A front rail across a shelf (a spice rack's bar) is about a quarter to a third of the item's height, and the headroom above the item is at least the rail's height (jar lift: headroom >= rail >= item height / 4), each a check() from the model's numbers. Not applicable without a rail.

## Decide first

| where boards meet | joint | kit call |
|---|---|---|
| a box corner, hand tools or a beginner | rebate (glued and pinned) | `wood.rebate(side, end)` |
| a box corner, table saw and a jig | finger (box) joint: the strongest easy corner | `wood.finger_joint(a, b)` |
| a box corner where end grain must not show | mitre, with splines or keys | `wood.mitre(a, b)` |
| a corner in plywood | rebate (a finger jig tears the veneer) | `wood.rebate(...)` |
| a box or drawer bottom | groove in all four walls, unglued | `wood.groove(wall, bottom)` per wall |
| a fixed shelf in a side | dado (housing) | `wood.dado(side, shelf)` |
| a carcass bottom that carries the load (a rack's lowest shelf) | a fixed shelf: dado, the sides at least 10mm past it (a skirt or plinth, typical) | `wood.dado(side, bottom)` |
| a carcass back | rebate on the sides' back edges | `wood.rebate(side, back)` |
| a front rail flush with a side's front edge (a spice rack's bar), a quarter to a third of the item's height | rebate on the side's front edge; set back from it, a dado | `wood.rebate(side, rail)` / `wood.dado(side, rail)` |
| a carcass top flush with the sides (or a bottom that carries nothing) | rebate across each side's end | `wood.rebate(side, top)` |
| a sliding lid | groove in three walls, the front lowered | `wood.groove(wall, lid, clearance=...)` |
| boards that must only touch (a hidden, unloaded joint) | butt, with a reason | `wood.butt(a, b, reason=...)` |
| a drawer's corners, an heirloom box | dovetails: tails on the sides, half-blind at the front | `wood.dovetail(side, front, half_blind=True)` |
| a table's apron, a frame's rail into a leg or stile | mortise and tenon: a tenon a third of the rail thick, 5 times that long, shoulders all round | `wood.mortise_tenon(leg, apron)` |
| a solid top on its base | buttons in a groove in the aprons, never glue or screws through; a breadboard end pegged through slots | `wood.Button`, slots sized with `wood.seasonal(...)`; `wood.movement(top, held_by=[...])` |
| a hinged lid | butt hinges: one leaf in the back's top edge, one in the lid's underside, the mortises open through the back's outside face; a lid stay | `wood.butt_hinge(back, lid)`; name the stay |

Never a plain glued butt for a box corner or a loaded shelf, and never a
loaded board in an end rebate: the load pulls it out of the joint. More rules in
`resources/decisions.md`; the numbers in `resources/numbers.md`.

## Steps

1. **One `Part` per board**, in an `Assembly`, each with its material
   (`plywood`, `pine`, `white_oak`; a wood not built in goes in
   `project.toml` as `[materials.birch] density = "0.67g/cm3"`, typical).
   Solid-wood furniture is `process = "wood"` (grain, movement, the cut
   list); a router job is `"cnc"`.
2. **Size the boards to overlap by the joint's depth.** Cuts cannot add material: the kit cuts where boards
   overlap. A box's walls each run the full outside length, so they overlap a wall's thickness at every corner; a
   shelf is longer than the span by two dado depths; a bottom is the inside size plus two groove depths. The typical
   depths: `wood.dado_depth(t)` (t/3), `wood.groove_depth(t)` (t/3), `wood.rebate_depth(t)` (t/2), `t` the board
   being cut. In `wood.rebate(a, b)` (and `dado`, `groove`), `a` gets the cut and keeps its length; `b` sits in it,
   sized to reach in. A rebated box: the two walls that are `a` run the full outside size, the other two (`b`) are
   shorter by two times `t - wood.rebate_depth(t)` (with t/2: by `t`).
3. **Name each joint** in the assembly's `build()`, assigned to `self`:
   `self.fl = wood.finger_joint(self.front, self.left, reason="...")`. In a
   loop, `setattr(self, f"dado_{i}", wood.dado(self.left, shelf))`. A
   pattern's instances are `self.shelves.instances` or `self.shelves[i]`.
4. **Read the refusal.** A joint a woodworker would not cut is `bad-joinery`, with the fix (`lengthen front by
   12mm`, `use wood.rebate`). The kit reads a board's thickness as its smallest extent, and a joint's depth along
   that axis: a piece lower than it is thick (a 9mm rim of 12mm stock) is read across its height, so a rebate, dado
   or groove in it can be refused as going through or too deep. Cut such a piece with a `Tool` and `Cut(...)`.
5. **Check.** `no_interference` between every pair of boards; a `gap()` for each clearance aicad can measure (a
   sliding lid's tongue: port the lid's top and underside and a grooved wall's inside face, then
   `gap(self.lid.top, self.left.inside, at_least=0.1*mm, at_most=0.25*mm)` and the same for the underside); a
   hinge's mortise by `aicad measure FILE "bbox(box.h_back.cut_by[h_hinge_0])"` (it reaches the back's outside
   face); a `check()` only for what it cannot. Render a section through a joint: `aicad render FILE --section xz:0`.

## Dovetails, drawbores, wedges, tenons that meet

- `wood.dovetail(side, front)`: a drawer's corner, tails on the side (its grain toward the joint), pins on the front,
  the boards overlapped as for a finger joint. `half_blind=True` at a drawer front (its `lap`, default a quarter of
  the front); `slope` 1:8 in a hardwood, 1:6 in a softwood; `count` from the width (pins 3mm or more at their narrow
  end). Refused: a slope outside 1:5 to 1:9, tails whose grain runs across them, a lap under 3mm or over half.
- `wood.mortise_tenon(leg, rail, routed=True)`: a router's round-ended mortise, the tenon's edges rounded to match;
  a blind mortise runs `extra` (2mm) past its tenon. `drawbore=10*mm`: a peg (`<name>_peg`) through holes offset
  1.5mm toward the shoulder. `through=True, wedged=True`: two kerfs and wedges, the mortise flared on the far face
  (the tenon's width must run along the leg's grain).
- Two tenons that collide in a leg (or come within 0.5mm) fail `wood.checks`: after both joints,
  `self.tm = wood.tenons_meet(self.mt_a, self.mt_b, how="mitre")` (or `"shorten"`: the second cut back).

## Sounds like

| the user says | they mean |
|---|---|
| "corners keep coming apart", "strong corner" | a named corner joint, not a butt |
| "box with a lid that slides out" | grooves in three walls, the front lowered |
| "my bookcase wobbles side to side" | a back in rebates, shelves in dados |

More in `resources/sounds-like.md`.

## Grain and movement (solid wood)

Give each solid-wood part `process = "wood"`, its `grain` axis ("x", "y",
"z"; default its longest), `sawn` ("flat", "quarter", "rift") and `boards`
(a glue-up). Lints: `wood-stock` names its stock (4/4 to 16/4), how far
it moves across its width and in its thickness, and each board's cup;
`wood-blank` a part thicker than 16/4 or wider than one board;
`wood-grain` grain across its length; `wood-cup` a flatsawn board cupping
over 1mm (cup goes as width^2 / thickness: narrower boards, quartersawn,
or hold it flat). The year is `[wood]` in `project.toml` (`rh`,
`temperature`, `made`). Size every slot, groove and gap that lets a board
move with `wood.seasonal(material, size, sawn=..., across="width" or
"thickness")`; check with `yield from wood.checks(self)` (tenon grain, glue
across the grain, a tenon moving over 1mm across its glue line warns
`wood-tenon-width`: twin tenons) and `yield wood.movement(board,
held_by=[...], moves_with=[...])`.

`wood.movement` moves the board across its width and in its thickness
(from the face it rests on, a top on its aprons, else its middle), and
every solid-wood holder and carried part moves too, the same season, about
its own fixed line: its glued joints' middle (an apron's tenons), else the
pegs through it (a breadboard), else its middle. So size for both:

- a tongue in a groove: the same wood and sawing either side moves alike in
  thickness; a groove in other stock needs the difference;
- a breadboard end: it swells across its own width, about its pegs,
  toward the top's shoulder: stand it off the shoulder by
  `wood.seasonal(wood, peg_x, sawn=...).swell` and a margin;
- a button: its stand-off and its tongue's bite in the groove, as the top
  and the apron both move;
- naming a board in `wood.movement` holds it flat (no `wood-cup`).

## What aicad does not check

Plywood, MDF and `process = "none"` boards carry no grain: say it in the docstring. Sliding dovetails and dovetailed
housings are not kit joints (write them out with `meeting` and `Cut`). A carcass's layout (full-height sides, levels,
a plinth, spans, anchoring a tall case), frames and tables are in `resources/decisions.md`, numbers in `numbers.md`.

## Known limits

- The skill is listed only for the woods its `aicad.toml` names (pine, oak, plywood, birch_plywood, mdf, birch, beech, maple, walnut, ash, white_oak, red_oak, cherry, poplar, douglas_fir, white_pine), the `wood` process or a wood kit call; a project's own wood (`[materials.sapele]`) does not list it: read it by name (`aicad skill making-joints`).
- A board's thickness is its smallest extent (see step 4).

## Resources

- `resources/decisions.md`: which joint where, by tools and material; lids, notches, hinges and stays; carcass layout, frames and tables.
- `resources/numbers.md`: depths, clearances and spans, with sources.
- `resources/sounds-like.md`: a user's words, and the joint they mean.
- `example/`: a pine drawer, finger-jointed, its 6mm plywood bottom in a groove.
