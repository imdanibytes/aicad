# Which joint, where

From the construction-conventions research (§1 boxes, §2 carcasses, §3
frames) and the woodwork-casework design guide (docs/sources/design-guides/woodwork-casework.md), which these rules replace.

## Box and drawer corners, by tools and skill

- Hand tools, or a beginner with a table saw: **rebate**, glued, plus brads
  or pins.
- A table saw and a jig: **finger (box) joint**, the strongest easy corner,
  for its large long-grain glue area.
- A show piece where end grain should be hidden: **mitre** with splines or
  keys. A plain glued mitre is weak (end grain to end grain).
- A skilled maker, an heirloom: **dovetail** (`wood.dovetail(tails, pins)`).
  On a drawer the tails are on the sides and the pins on the front (and
  back): pulling the drawer by its front then cannot draw the joint apart.
  Half-blind at the front (`half_blind=True`), so the tails do not show on
  its face; through at the back. Tails slope 1:8 in a hardwood, 1:6 in a
  softwood (typical); a pin is never under 3mm at its narrow end.
- **Never** a plain glued butt for a box corner.

## By material

- **Plywood**: rebates or lock mitres. A finger-joint jig suits plywood
  poorly (it tears the face veneer), and a mitre slightly off shows the core.
  A finger joint in plywood needs its reason (a zero-clearance jig, a CNC
  router with dog-bones).
- **Solid wood**: every joint; the grain runs around a box (horizontal on
  every side) so it moves evenly.
- **MDF**: holds screws poorly in its edges; glued dados, confirmat screws
  or cam fittings.
- **Birch plywood** (Baltic birch): use the built-in `plywood` (0.60g/cm³),
  or define it in `project.toml`, `[materials.birch_plywood] density =
  "0.7g/cm3"` (about 0.68 to 0.72g/cm³ is quoted, typical). Both names list
  this skill; plywood's rules apply.

## Bottoms, backs and panels

- A box or drawer bottom sits in a **groove** in all four walls, about 6mm up
  from the bottom edge, and floats unglued. A solid-wood bottom wider than
  about 300mm must have room to expand in its groove.
- A carcass back (6mm plywood) sits in a **rebate** on the back edge of the
  sides (and top), glued or screwed to every fixed shelf. The back is what
  stops the case racking.
- A solid panel in a frame floats in a groove; never glue it all round.

## Shelves

- A fixed shelf sits in a **dado** across the side: the default. Pocket or
  confirmat screws are acceptable in plywood without dado tooling (a named
  support, with its reason). A plain butt with nails is not acceptable for
  a loaded shelf.
- Have at least one fixed shelf in a tall unit (it braces the case).
- **A carcass bottom that carries the load is a fixed shelf** (a spice
  rack's or a bookcase's lowest shelf): it sits in a **dado** across each
  side, the sides running at least 10mm past it below (a skirt, or a plinth
  that lifts it off the wall or the floor), typical. A taller skirt only
  adds material under the housing, and a user's base height can force one. Never in a rebate at
  the sides' ends: a load on a board in an end rebate pulls it out of the
  joint (the rebate's open side faces the load, so only the glue and the
  pins hold it), while in a dado the side's material under the housing
  carries it.
- A top flush with the sides' top sits in a **rebate** across each side's end
  (a dado at a board's end is a rebate: the kit says so); so may a bottom
  that carries nothing (a closed box's bottom over a plinth that is the
  real floor).

## Which board is cut

- `wood.rebate(a, b)`: `a` gets the step and keeps its length; `b` sits in
  it and is shortened, its end reaching `wood.rebate_depth(t)` into `a`.
  A rebated box: the two walls that are `a` run the full outside size; the
  other two are shorter than it by two times `t - wood.rebate_depth(t)`
  (by `t` at half depth). A carcass back: `wood.rebate(side, back)`, the
  side stepped, the back sized to reach into the steps.
- `wood.dado(a, b)` and `wood.groove(a, b)` likewise cut `a` (the side, the
  wall) and size `b` (the shelf, the panel) to reach in.

## Rails

- A **front rail** (a bar or lip across the front that keeps jars or books
  on a shelf) flush with a side's front edge sits in a **rebate** on that
  edge: `wood.rebate(side, rail)`. Set back from the edge, it sits in a
  **dado** across the side's face: `wood.dado(side, rail)`. The kit says
  which when it refuses the other.
- **Its height**: about a quarter to a third of the item's height above
  the shelf (a 100mm jar: a 25 to 33mm rail), typical: lower and a jar
  tips over it, higher and the jar must be lifted far to clear it.
- **Jar lift**: the headroom above a jar (the shelf to the next shelf's or
  the top's underside, less the jar's height) is at least the rail's height
  above the shelf, so a jar lifts straight over the rail; with less, say
  that a jar is tilted out over it.
- Together: headroom >= rail >= item height / 4. State both as `check()`s
  computed from the model's numbers:

      yield check("the rail is a quarter to a third of the jar's height (typical)",
                  JAR_H / 4 <= self.rail_h <= JAR_H / 3)
      yield check("jar lift: the headroom over a jar is at least the rail's height",
                  self.clear_h - JAR_H >= self.rail_h)

## Sliding lids

- Grooves near the top of the two long walls and the back; the front wall is
  lowered to the grooves' bottom so the lid passes over it.
- The lid is a flat panel in narrow grooves, or rebated on three edges to
  leave a tongue, or bevelled (10 to 15deg). Its grain runs the way it
  slides. Give it clearance: a lid that fits exactly jams in humid weather.
- In the kit: `wood.groove(wall, lid, clearance=0.15*mm)` for each of the
  three walls. Measure the tongue's clearance, not the constants that made
  it: give the lid a port on its top and underside and each wall one on its
  inside face, and in the assembly's `checks()`:

      for face in (self.lid.top, self.lid.underside):
          yield gap(face, self.left.inside, at_least=0.1 * mm, at_most=0.25 * mm)

  Each face clears the groove by the groove's clearance (0.15mm), so the
  tongue is 0.2 to 0.5mm thinner than its groove. `aicad measure FILE
  "distance(box.lid.top, box.left.inside)"` shows the same number. `gap()`
  reads the nearest points of the two faces: across a groove that is a lip
  of the groove (the groove's roof or floor edge), which is the clearance
  you mean only when the lid's face is level with that lip; check where it
  landed (`aicad measure` prints both points) and, to measure the groove's
  floor or roof itself, port that face of the cut (`self.left.cut_by[...]`).
- **Sizing the lid from its grooves** (`wood.groove` cuts the groove to
  the lid, so the lid's size is yours to choose):
  - its width (across the grooves): the inside width plus two groove depths,
    less the clearance each side (0.15 to 0.25mm, typical);
  - its length: from the front wall's outside face (or flush with it) back
    to the back wall's groove, its depth less the clearance;
  - its thickness: the groove's width less two clearances; the tongue of a
    thicker, rebated lid likewise;
  - its height: the grooves' lower edge at the walls' height less the lid's
    thickness less the groove's top lip (3 to 4mm below the top edge,
    typical), and the front wall lowered to that edge.
  Compute each from the params in `build()`, and check one with `gap()`.
  A `wood.sliding_lid` that sizes and grooves it in one call, and a
  sliding-lid example, are a later kit pass.
- **A finger notch** to slide it by: a shallow scoop or slot near the lid's
  front edge, across the grain, no deeper than about half the lid's
  thickness, typical (a through slot weakens a thin lid). Or a small knob,
  or the lid left proud of the front wall. Cut it in the lid (an `Extrude`
  cut on its top face) and state its depth in a `check()`.

## Hinged lids and doors

`wood.butt_hinge(back, lid)` places the hinges and cuts their mortises; a
lid stay is still named only (docstring and bill of materials).

    self.hinges = wood.butt_hinge(self.back, self.lid, reason="the lid lifts on two butt hinges")

It needs the lid resting on the back's top edge, its back edge flush with
the back's outside face. It registers `hinges_meeting`, the hinges
`hinges_hinge_0` and `hinges_hinge_1` (`wood.ButtHinge` parts, steel,
`process = "none"`) and the cuts `hinges_back` and `hinges_lid`. Defaults
(a narrow 50mm butt hinge, typical): `length=50*mm`, `leaf=12*mm` (each
leaf's width from the knuckle's centre), `thickness=1.5*mm`, `knuckle=4*mm`
(its diameter), `count=2` (3 on a tall door), each set in one hinge length
from its end (`inset=`). It refuses a leaf wider than the back's edge and
a lid not on the back's top edge, with the fix.

- **Butt hinges** (a pair, or three on a tall door): the usual for a box lid
  or a cabinet door. Which faces the leaves lie on:
  - one leaf in a mortise in the **back wall's top edge**, the other in a
    mortise in the **lid's underside**, along its back edge; each mortise
    as deep as the leaf is thick, so the lid closes flush;
  - each mortise **runs out through the back's outside face** (open on the
    knuckle's side): the leaf's width is measured in from that face, never
    a pocket centred in the edge or closed short of the face, where the
    knuckle could not sit behind it;
  - a leaf **no wider than the edge** (measured from the knuckle's centre):
    a 12mm edge takes a 12mm leaf, its mortise 10mm into the edge;
  - the **knuckle** behind the back wall's outside face by its radius, its
    centre on the joint line between the back's top and the lid's
    underside, so the lid turns clear of the back;
  - never a leaf screwed into the **lid's edge**: a plywood edge is end-on
    plies, and its screws split them (as do screws in any thin edge); never
    both leaves flat on the outside of the back;
  - set in from each end by about the hinge's own length, typical.
  Written out instead of the kit: the mortises as `Extrude(..., cut=True)`
  on the back's top face and the lid's bottom face, each sketch reaching
  past the back's outside face, and measure where they are.
- **Measure** a mortise: `aicad measure FILE "bbox(box.hinges_back.cut_by[hinges_hinge_0])"`:
  its box reaches the back's outside face (the back's y there), is the
  leaf's thickness deep and `leaf - knuckle/2` into the edge. `bbox` of a
  hinge part shows the knuckle its radius behind the face.
- **A piano (continuous) hinge**: a long lid that must not twist or sag (a
  chest, a toy box, a lid wider than about 600mm, typical), or thin stock a
  butt hinge's screws would split. Surface-mounted, no mortise.
- **A lid stay** (a support) on any lid that opens upward and stays open,
  so it cannot slam or fall back: a friction or soft-close stay on a toy
  box or a chest, where it matters for fingers. Mount it so it does not
  foul the box's contents; its rating matches the lid's weight.
- **Check**: the leaves' mortises are on the back's top edge and the lid's
  underside, open through the back's outside face (measured), the lid
  clears the back wall as it turns (the knuckle's centre on the joint line,
  its radius behind the back face), and the hinges, their screws and the
  stay are named in the docstring and the bill of materials (a
  `check("...", True)` proves nothing: see designing-an-object).
- **Loads**: the lid resting on the walls needs no `load=` (a closure); a
  child sitting on it is `"down"` on its top. A free-standing box rests on
  its walls' bottom edges (`"up"` there), not on a bottom raised in its
  grooves.

## Writing a joint out

A joint the kit lacks (a sliding dovetail, a lock mitre, a stopped dado) is
`meeting(a, b)` and `Cut(a, by=...)` in the assembly: the kit's calls are
exactly these, recorded. Name it in the docstring.

## Carcass layout (bookcases, cabinets, racks)

From the research's §2 and the M2c guide's casework structure.

- **Two sides run the full height**, floor to top (or, in a framed piece,
  four continuous posts). The shelves, the bottom and the top are fixed
  *between* them at levels you name. Never build a tall piece as segments
  stacked between shelves, or set each shelf on the one below: no maker
  builds it that way, and the model then has no part that is "the side".
- **Levels from params**: name the heights once and place every shelf on
  them, `self.levels = Datum.offsets(self.origin, heights)` and
  `.on(self.levels[i])`; the dados come from the same list.
- **The bottom is raised** off the floor on a plinth or toe kick (the sides
  running past it, a skirt, or a rail under its front): a loaded bottom is a
  fixed shelf (Shelves, above).
- **The back stops racking** (folding into a parallelogram): a 6mm plywood
  back in rebates, fixed to every fixed shelf, the top and the bottom. A
  case with no back needs another brace (a fixed shelf glued into its dados,
  a rail, a diagonal).
- **A tall case is anchored to the wall**: taller than about 700mm, or
  twice its depth, a strap or bracket into a stud from the top rail or the
  top (ASTM F2057's practice, recommended for bookcases): name it in the
  docstring's bill of materials (the catalog has no anchors yet, M7a).
  aicad has no tip-over check (M8): state the rule as a `check()` from the
  model's height and depth.
- **Spans**: a shelf longer than its board's span sags (`numbers.md`): a
  thicker board, a hardwood front lip on edge, or a divider. aicad has no
  sag check (spec §10, Later): a `check()` of the span.
- **A mirror pair**: a turn about z cannot make a left side into a right one
  (its back rebate would face forward), so the right side is the left's
  mirror image: a subclass that cuts on the other edge (`HAND = -1`), until
  aicad has a mirror placement (Later).

## Frames (picture and mirror frames)

From the research's §3 and the M2c guide's mitred frame.

- **Four rails, mitred at 45deg**, opposite rails exactly equal; each rail's
  length is measured on the rebate's edge, the picture's size plus its
  play, not on the outside.
- **A rebate along the back inner edge** of every rail holds the stack
  (glass, mount, picture, backing): as deep as the stack plus about 1mm for
  the points that hold it, a lip of 6 to 10mm, and 1 to 2mm of play overall
  so glass cut to a tolerance drops in (fitting play, not wood movement: a
  rail moves little across its narrow width).
- **Reinforce the mitres** of a frame that hangs: splines or keys across
  each corner, or V-nails under it. A plain glued mitre is weak.
- **A hanging slot** or hanger in the top rail's back, in the land outside
  the rebate.
- **In aicad**: four plain rail parts (two part patterns of one `Rail`,
  turned into place), each long enough to overlap its neighbours at the
  corners, and `wood.mitre(a, b)` at each corner. Mitre first, rebate
  after: `wood.mitre` splits each corner's overlap on its diagonal, and
  refuses a rail that already carries the rebate (`meeting(top, left) is
  not a box ... it has no half`), because the cut leaves the overlap no
  longer a box. So cut the rebate in the assembly, in all four rails at
  once: one `Tool` block (the opening: the glass's size plus play, as deep
  as the stack plus 1mm) and a `Cut(rail, by=self.opening)` per rail, so it
  runs continuous round the corners. Not an `Extrude` cut inside each rail.

## Tables

From the research's §4 and the M2c guide's tables.

- **Four legs**, continuous from the floor to the top, joined by an
  **apron** (four rails) just under the top: the legs carry the load, the
  aprons stop racking. The apron is tenoned into the legs (mortise and
  tenon: the mortise in the leg), or doweled or pocket-screwed on a small
  table.
- **The top overhangs the apron** on every side (25 to 50mm, typical) and,
  in solid wood, is fixed so it can move across its grain: buttons in a
  groove in the apron, or figure-8 fasteners, never glued or screwed tight
  all round. A plywood or MDF top may be screwed.
- **A tapered leg** tapers on its two inside faces only, from just below
  the apron to the floor, so its outside faces stay plumb: `Extrude` the
  stock, `Split` its two inside faces at the knee, `Draft` the pieces below:

      self.stock = Extrude(Sketch.rect(self.section, self.section), self.height)
      self.knee = Datum.offset(self.origin, self.height - self.apron)
      self.split = Split([self.stock.side["+u"], self.stock.side["+v"]], at=self.knee)
      self.draft = Draft(self.split.below, self.taper, neutral=self.knee)

  The table turns each leg so its tapered faces point inward.

## Movement, round two

`wood.movement_ok` moves the board across its width and in its thickness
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
- naming a board in `wood.movement_ok` holds it flat (no `wood-cup`).
