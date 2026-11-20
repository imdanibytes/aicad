# Wood and timber, round two (plan rev 2, item 12)

Date: 2026-10-28. Plan: https://claude.ai/artifact/VGysRM2XGMJFGy5reHRnzt, briefs
`/mnt/project-files/plans/next-steps-rev2-briefs.md` "### 12.". Daniel approved all plan items (2026-10-28 07:48).
OCCT block: 490-499.

## Goal

The wood kit cuts the joints a furniture maker cuts and checks them; seasonal movement is read in the thickness and
in every wood part that holds a board, not the board alone in plan; the cut list lays the parts on the boards a
woodworker buys; the framing kit cuts a free end plumb or level, places each skew nail as a line through the built
members, and reads the true contact patch of members that cross at an angle.

Sources (findings): table 2, 3, 4, 5, 9, 10 (`docs/superpowers/practice/2026-10-28-table-wood-findings.md`); shed 5,
7 (`docs/superpowers/practice/2026-10-28-shed-timber-findings.md`). Every figure that is not computed is a `Source`
(kind "standard" or "typical") in `aicad.wood_rules` or `aicad.framing_rules` saying where it is from and whether it
was read; values from memory say so. Mismatches stay visible: no fitting carve-outs. Pure-Python kits stay free of OCP
(`aicad.kits.*` never imports OCP or `aicad.kernel`).

## A. Joinery (table 2, 3, 4)

- **`wood.dovetail(tails, pins, *, count=None, slope=None, half_blind=False, lap=None, clearance=0mm, reason=)`.**
  Through dovetails at a box or drawer corner, like `finger_joint`: the boards overlap by the joint's depth, the
  tails' and the pins' shapes cut from each by kit Tools (trapezoids in the tails board's face). `slope` the tails'
  slope as rise:run, default by species (1:8 hardwood, 1:6 softwood, `wood_rules.DOVETAIL_SLOPE`, typical); `count`
  the tails, default from the width (a tail about 1.5 to 2.5 times the pin's widest, half pins at each edge).
  `half_blind=True`: the pins board keeps a `lap` (default a quarter of its thickness, typical) over the tails' ends
  (a drawer front). Refused (`bad-joinery`): not a square corner; a slope outside 1:5 to 1:9; a pin narrower than
  3mm at its narrow end; a tails board whose grain does not run toward the joint (the tails would be short grain);
  a lap under 3mm or over half the pins board. `wood.checks` reads it as glued (long grain on the tails' cheeks).
- **`wood.mortise_tenon(..., extra=None, routed=False, drawbore=None, wedged=False)`.**
  - `extra`: the mortise is deeper than its tenon by `extra` (default `wood_rules.MORTISE_EXTRA`, 2mm typical, for
    glue and chips) on a blind tenon; 0 for a through tenon. The 6mm bottom rule then reads the mortise's depth.
  - `routed=True`: the mortise's ends are round (a router's or a mortiser's, radius half the tenon's thickness), and
    the kit rounds the tenon's edges to match (a Cut of the rail by the complement), so they fit; the drawing reads
    the round ends. Default False: a mortise squared by chisel.
  - `drawbore=Peg-like spec` (a diameter, e.g. `10*mm`, or a `(diameter, offset)`): a peg hole through the mortise's
    cheeks and the tenon, the tenon's hole offset toward the shoulder by `offset` (default 1.5mm, typical 1 to 3mm),
    so driving the peg pulls the shoulder tight. The kit places the peg (a bought dowel part, like the table's `Peg`)
    and cuts both; the offset overlap of peg and tenon is a declared interference, not a clash. Refused: a peg over a
    third of the tenon's width, a hole nearer the tenon's end or the leg's face than the peg's diameter, an offset
    outside 0.5 to 3mm. The peg's grain runs along it.
  - `wedged=True` (needs `through=True`): two saw kerfs across the tenon's end, each a wedge (a part) driven in, the
    mortise flared on the far face by `wood_rules.WEDGE_FLARE` (typical, 1:8 over a third of the depth). The kerfs
    must spread the tenon along the leg's grain (else the wedges split the leg): refused otherwise.
- **`wood.tenons_meet(j1, j2, how="mitre"|"shorten", gap=1mm)`.** Two mortise and tenon joints into the same leg whose
  tenons collide: mitre both tenons' ends at the bisector, or shorten the second, leaving `gap`. `wood.checks` fails
  when two tenons in one leg collide (or come closer than 0.5mm) and names `wood.tenons_meet` as the fix.

## B. Movement (table 5)

- **In thickness.** `wood.movement` moves the board in its thickness too (the thickness coefficient), against holders
  that bound it there (a tongue in its groove, a top over a button's tongue): blocked or bite-short as in the width.
  The message gives the thickness movement (the table's 25mm top: about 0.3mm).
- **Holders that move.** Every solid-wood holder (and carried part) moves with the same season across its own grain,
  about its own fixed line: the middle of its glued joints with other parts (an apron's tenons: the middle of the
  tenon's width), else its middle. An apron's groove moves with the apron; a breadboard moves across its width
  (along the top's grain) about its pegs. The checks combine both movements, the same season in each.
- **Aprons in their mortises.** Each glued mortise and tenon reports the tenon's movement across its glued width
  (the table's 75mm tenon: about 0.8mm), and warns `wood-tenon-width` when it moves more than
  `wood_rules.GLUE_MOVE` (1mm, typical) across its cross-grain glue line: split it into twin tenons, or allow it.
- **Cupping.** `wood_rules.cup(species, sawn, width, thickness, swing)`: a flatsawn board cups because its face
  nearer the bark moves tangentially and its face nearer the pith partly radially. Cup (the sagitta) = w^2 * k /
  (8 t), the curvature k from the two faces' strain difference over the year (typical model, labelled so); rift and
  quarter about none. The `wood-stock` info gives each board's cup (a glued-up top: each board of width/boards);
  `wood-cup` warns when a part's board cups more than `wood_rules.CUP_LIMIT` (1mm, typical) and nothing holds it
  flat (no breadboard, button or batten names it in `wood.movement`), naming narrower boards or quartersawn stock.

## C. The cut list (table 9, 10)

- **Mixed sawing.** A part's `sawn` may be a tuple, one per board (`boards = 5`, `sawn = ("quarter", "flat",
  ...)`); its width movement is the sum of its boards' (each `width / boards` wide unless `board_widths=` gives them),
  its cup the worst board's. `wood-mixed` (info) names a top that mixes sawings and the step at each glue line over the
  year between neighbours that move differently.
- **Boards to buy.** `[wood] stock` in `project.toml` lists what the yard sells (each `{quarter, width, length,
  species?}`; default rough hardwood at 150, 200 and 250mm wide in 2.4, 3.0 and 3.6m lengths, typical). The fab pack
  lays every wood part's rough blank (each glued-up board its own strip, its grain along the board's length) on the
  fewest boards by first-fit decreasing guillotine packing per species and quarter, with a saw kerf, and writes:
  - `wood.md`'s "Boards to buy": each board, what is cut from it and where, and its yield; the waste is the layout's
    offcuts plus `wood_rules.DEFECTS` (10%, typical) for knots and checks, replacing the flat 30%;
  - `wood/boards.svg`: each board's layout drawn to scale, parts labelled;
  - glue-up order: a glued-up panel's boards are taken in sequence from one board where they fit, so the grain and
    colour run on across the panel (`matched` in the table), else noted as from different boards.

## D. Timber (shed 5, 7)

- **`framing.end_cut(member, end="b", cut="plumb"|"level"|"square", at=None)`.** A free end cut plumb (a vertical
  plane) or level (a horizontal one), through the end's long point on the member's upper face (or `at`, a point of
  the assembly), by a `TrimTool` sized to the member. The shed's rafter tails are cut plumb (a fascia's line).
  `framing.checks` checks the member stays one piece and the cut removes something.
- **Skew nails as geometry.** `framing.nail(..., skew=True)` places each nail as a line: driven into `through`'s side
  face at `framing_rules.SKEW_START` (a third of the nail's length, typical) from the contact, at
  `framing_rules.SKEW_ANGLE` (30 degrees to the member, typical), alternating faces. The check intersects each line
  with the built bodies (exact, `aicad.kernel`) to read its length in each member, replacing two thirds of its
  length; a nail that comes out of a face of `into` (`framing-nail-through`) or misses it fails, naming how far. The
  lines are kept for the drawing and the fab pack's nail schedule (where each skew nail goes).
- **The contact patch.** A face-nailed joint of members crossing at an angle (a brace across studs, a collar on a
  rafter) reads its true contact face (the common face of the two bodies, a parallelogram), and fits its nails' row
  within it at EC5's spacings along `through`'s grain and the edge distances of both members, not their bounding
  boxes. The message gives the patch's size and angle.

## Not in this round

Dovetailed housings and sliding dovetails, a drawer's runners, finishes and their effect on movement, defects and
figure in the cut list, a lumberyard's grades (FAS) and prices, nails drawn as bodies, splices.

## Tests

Each part has unit tests (refusals, the geometry's volumes, the checks' messages) and Hypothesis fuzz tests with
`ci` and `fuzz` profiles: a random dovetail builds to the overlap's volume or names its rule; movement is linear in
the season and adds over the boards of a mixed top; cup grows as w^2 / t; the packing never overlaps two blanks, keeps
each inside its board, and uses no more boards than one per blank; a skew nail's lengths in the two members add up to
no more than its length.

## Examples

- The table: routed mortises 2mm deeper than their tenons, the tenons rounded to match; its top's movement in its
  thickness, the aprons and breadboards moving too; each board's cup; the boards to buy laid out.
- The shed: plumb tail cuts on its rafters; its skew nails as lines.
- Dovetails, drawbores, wedges and tenons meeting are shown in tests and the making-joints skill.

## Outcome

Landed 2026-10-28 on branch `claude/project-thread-esavv0`, merged straight to master. Built in four parts, each
reviewed, then merged and reviewed once more as a whole.

- **A:** `wood.dovetail`, `mortise_tenon(extra=, routed=, drawbore=, wedged=)`, `wood.tenons_meet`, the collision
  check. New core mechanism: `Meeting.made` and `Meeting.frame_at`, regions and frames a kit sizes from an evaluated
  meeting (pure Python makers, so the kit still imports no OCP); parts that declare `_kit_interferes` (a peg in its
  offset hole, a wedge in its kerf) are not `parts-overlap`. Drawings read rounded edges as "rounded R4".
- **B:** movement in thickness, holders and carried parts that move, `wood-tenon-width`, `wood_rules.cup` and
  `wood-cup`. A board named in `wood.movement` is held flat: a `flat` channel from the checks to the lints
  (`check_run`, `kernel/measure/run.py`, `_build._verdicts`). The spec's "0.3mm" was the flatsawn figure; the
  quartersawn top moves 0.54mm in its thickness.
- **C:** mixed sawings (`rules.Sawings`, `board_widths=`, `wood-mixed`), `[wood] stock`, `aicad.kits.wood.wood_layout` (reusing
  `board_rules.nest` with turning off), "Boards to buy" and `wood/boards.svg`. Beyond the spec: a thin blank may be
  planed from a thicker board's offcut (up to 1.5 times its quarter), so 14 buttons don't buy a 2.4m 4/4 board.
- **D:** `framing.end_cut` (plumb, level or square, through the corner it keeps at full length), skew nails placed as
  lines in the kernel from the members as built (30° to the square of the joint, started a third of the length back)
  and read by every nail check and `timber.md`'s skew-nail schedule, and the true contact patch (the common face,
  split into convex pieces). The shed's 90mm skew nails into 47mm members came out of the far face: 24 joints now take
  3.35x75 nails. Its rafter tails are cut plumb on a fascia line.
- **Review fixes:** the wood and framing checks read shapes shared by like parts with destructive booleans (OCCT-082,
  some already on master); all are `nd_common` now, with a test that builds the table and the shed and compares every
  shared shape. A mixed glue-up's `wood-cup` names its worst board.
- Also: `docs/guide/bought-parts.md`'s three snippets marked `python fragment` (a failing doc test on master).

No OpenCascade issue turned up: 490-499 are unused.

Carry-overs:
- Skew nails are not drawn on the shop drawings, a nail through a third member isn't read, and the face a skew nail is
  driven from isn't chosen to keep it over `into` (one end-rafter nail reaches 34mm, over its 30mm 8d).
- The skew-nail schedule gives each joint in the axes of the assembly that made it, not the model's.
- Drawings don't dimension a dovetail's layout or a drawbore's offset; `reference.py` and the features page don't
  list the new joints.
- `wood.seasonal` refuses a mixed sawing tuple.
- The cut list buys whole boards: no cut-to-length boards, resawing, grades, prices, figure or colour matching.
- Every new wood figure (dovetail slopes, mortise extra, drawbore offset, wedges, cup model, glue movement, defects,
  stock sizes) is typical and from memory; the cloud box can't reach the Wood Handbook.
- The table's build went from about 10s to 26s in the cloud box: the movement check now slices in three axes.
