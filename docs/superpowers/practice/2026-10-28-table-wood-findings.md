# Solid-wood dining table: status and findings

One of the five test objects that followed the first wave (a folding camp chair, a hose valve, this table, a flexure
gripper, a shed frame). It stresses wood as a material: grain direction, seasonal movement, and joinery cut by hand
or by router. It is a dining table for six in quartersawn white oak (`examples/table`), 1800 x 900mm and 750mm high:

- four 68mm riftsawn legs;
- four 22 x 100mm aprons, each tenoned into its legs (eight `wood.mortise_tenon` joints);
- a top of five edge-glued boards, 25mm thick, with a breadboard end at each end, on a tongue and pinned by three
  pegs (the outer two in slots);
- fourteen buttons in a groove in the aprons, holding the top down while it moves.

It builds in about 10s with all 11 checks passing and no warning; each wood part also carries a `wood-stock` info.
The top moves 9.4mm across its 900mm over the year (30% to 65% RH at 21°C, made at 8% MC). `wood.movement` moves it
through that year against every apron, breadboard and peg that holds it, and checks that each button keeps 3mm of
tongue in its groove.

The fab pack (about 40s) holds:

- `wood.md`: the cut list, with each part's stock (12/4 legs, 5/4 aprons and top, 4/4 buttons), its rough size and
  its board feet;
- the lumber to buy (48.8 bd ft with 30% waste);
- the parts that move;
- a verified 29-step build order, whose step 6 glues the base up on the bench.

Before this, aicad's wood kit cut joints by geometry alone. It had no grain, no movement, no wood process, no species
data, no stock sizes and no mortise and tenon. Its skill said grain, glue and movement are not modelled.

## What aicad gained for it

- **`aicad.wood_rules`** (pure Python):
  - **Species.** Twelve woods by their radial and tangential dimensional change coefficients (Wood Handbook table
    4-5); plywood, MDF, HDF and hardboard count as stable.
  - **EMC.** The equilibrium moisture content by the Hailwood-Horrobin sorption model (the Handbook's equation 4-5).
  - **Movement.** A board's movement by sawing:
    - flatsawn: its width moves tangentially;
    - quartersawn: its width moves radially;
    - rift: the mean of the two.
  - **The year.** A `Season`: the driest and dampest EMCs and the MC the wood is made at.
  - **Stock.** NHLA quarters 4/4 to 16/4 and their dressed thicknesses, and board feet.
- **`process = "wood"` and `[wood]` in `project.toml`** (`rh`, `temperature`, `made`). A part declares its `grain`
  axis (default its longest extent), how it is `sawn` and its `boards`. Bad values are `bad-profile`. Three lints:
  - `wood-stock` (info): the species, sawing and grain; the finished size; the stock it is dressed from; its board
    feet; how far it moves over the year;
  - `wood-blank`: a part thicker than 16/4 dresses to, or wider than a 200mm board without `boards`;
  - `wood-grain`: a part whose grain runs across its length.
- **`wood.mortise_tenon(leg, rail, clearance=, through=, glued=)`.** The tenon is modelled on the rail and the
  mortise is cut by the overlap. It is refused (`bad-joinery`) when:
  - the rail only touches;
  - it runs on past the leg;
  - there are no shoulders (a housing);
  - the tenon is under a quarter or over half the rail's thickness;
  - it goes through without `through=True`;
  - it leaves under 6mm at the mortise's bottom.
- **`wood.checks(self)`.** For each glued kit joint:
  - glue across the grain over 100mm fails, naming how far the moving part moves;
  - a tenon whose grain runs across it fails (short grain);
  - a tenon shorter than 5 times its thickness warns `wood-tenon`.
- **`wood.movement(board, held_by=, moves_with=, fixed_at=, bite=)`.** It moves the board's pieces through the year
  from its fixed line:
  - slices of up to 25mm, each moved by its own distance;
  - each button moved whole.
  It fails where a piece runs into what holds it, giving how far it moves there and how much room it has. It also
  fails where a button keeps less than `bite` in its groove at the driest.
- **`wood.seasonal(material, size, sawn=, across=)`** returns the shrink and swell over the project's year. The table
  sizes every slot, groove and stand-off with it.
- **`wood.Button`:** a tabletop button part.
- **The build order takes glue-ups off as one.** No single part of a glued four-leg base comes off alone. When the
  greedy disassembly is stuck, `build_order.glue_ups` tries connected groups of parts joined by permanent kit joints
  (glued wood joints and welds, `kits.permanent_pairs`), up to four, smallest first. The step lists the group's other
  members as companions, with the note "glued up on the bench first".
- **The fab pack's `wood.md` and `wood/cutlist.csv`.** The BOM's blank reads, for example, "white oak, riftsawn,
  grain along 725mm, from 12/4 (wood.md)".
- **The making-joints skill** covers the mortise and tenon, buttons and breadboards, and how to declare grain and
  check movement.
- **Tests:**
  - `tests/test_wood.py`: EMC and coefficients against the Handbook, the `[wood]` section, the joint and its
    refusals, the short-grain and cross-grain fails, and the lints.
  - `tests/test_fuzz_wood.py`: EMC rises with humidity, movement is linear and a year adds up, the stock is the
    thinnest that dresses to a thickness, and a random tenon either builds to its volume or names its rule.
  - `tests/test_table.py`: builds clean, the top moves free, a flatsawn top fails, and the fab pack.
- **No OpenCascade bug turned up**, so the 300-309 block is unused.

## Where aicad fell short (findings)

1. **The build order could not take a glued frame apart.** The first fab export failed `no-build-order`: every leg
   is held by two tenons and every apron by two mortises, so nothing comes off alone. Glue-ups (above) fixed it. The
   bench order inside a glue-up (the two end frames first, then the long aprons) is not planned: it is one step.
2. **No dovetail, drawbore or wedge.** The kit has finger joints, rebates, dados, grooves, mitres, butts, hinges and
   now the mortise and tenon. A dovetailed drawer, a drawbored tenon (the peg hole offset to pull the shoulder tight)
   or a wedged through tenon have to be written out with `meeting` and `Cut`.
3. **The mortise is cut exactly to the tenon.** It has no extra depth for glue and no clearance on the cheeks by
   default (`clearance=` grows every face alike). A real mortise is 1-2mm deeper than the tenon, and its ends are
   round when routed: a routed tenon must be rounded, or the mortise squared by chisel. Neither is modelled.
4. **Two tenons in one leg are left to the modeller.** The table's tenons pass because each is centred in its apron
   and the aprons are set back. Nothing mitres or shortens them where they meet; `no_interference` would catch a
   collision, but the kit does not propose the fix.
5. **Movement is checked one board at a time, in plan.** `wood.movement` moves the top across its width only. It
   does not cover:
   - its thickness (a 25mm top moves 0.3mm);
   - cupping, or a flatsawn board's bow;
   - the aprons' own movement in their mortises: a 75mm tenon glued across a leg's grain moves 0.8mm, which passes
     under the 100mm rule but is real;
   - the breadboard's own movement along the top's grain.
6. **The hold-downs are geometry only.** The buttons' screws, and the pegs' fit, are not modelled. The check finds a
   button's tongue in its groove by bounding boxes, not by the screw that pulls it up. The centre pegs have to be left
   out of `held_by`: a pin at the fixed line is tight by design, and the slice that holds it reads as a collision.
7. **Drawings don't dimension assembly cuts.** The legs' mortises and the breadboards' peg holes are cut by the
   assembly (`Cut(leg, by=meeting)`), so each leg's drawing carries "undimensioned-feature: not checked (assembly
   cut)": eight of the pack's nine gaps. A shop needs the mortise's position and size on the leg's drawing.
8. **The wood data is remembered, not read.** The cloud environment blocks fs.usda.gov, the wood-database and
   Wikipedia. The coefficients, EMC constants and NHLA thicknesses are as remembered, and `wood.md` says so. The EMC
   model checks against the Handbook's table at three points; the coefficients are not checked against a source.
9. **The cut list has no optimiser.** It gives board feet and a flat 30% waste. It does not lay parts out on boards,
   match grain across a glued-up top, or choose which face shows.
10. **A part is one sawing.** A leg is "rift" as a whole. A glued-up top can't mix flatsawn and quartersawn boards,
    and there is no figure, colour match or defect.
11. **The exploded view overlaps.** `apron_w` and `buttons_w[0]` overlap in `explode-iso.png`: the buttons sit inside
    the apron's groove, and the explode moves them a step apart but not clear.

## Not modelled (what the table still lacks)

- Tapered or shaped legs, a chamfer or roundover on any edge, and a finish (oil, varnish) with its effect on
  movement.
- The buttons' screws and the drawbore offset in the pegs.
- Corner blocks, a centre stretcher or a slide-out leaf.
- A real stock list from a lumberyard (lengths, widths, grades such as FAS) to plan cuts against.

## Follow-up: assemblies and build order (plan rev 2 item 2, 2026-10-28)

Finding 1: a glue-up taken off as one now prints its bench order ("leg_1 and leg_2 to apron_e"), and each step says what it is glued to.

## Follow-up: the buttons' screws (hardware spec §3, 2026-10-28)

This closes half of finding 6 and the "buttons' screws" line of "Not modelled".
- **Buttons:** each one is `wood.Button(screw=WOOD_8_PAN)`, with a #8 shank hole up through its body.
- **Top:** it has a 16mm hardwood pilot over each button (`Top(button_y=, button_x=)`, from the same places by `wood.Button.screw_at`).
- **Hole specs:** `hole.clearance` and `hole.pilot` now take a `WoodScrew`, so the connection graph finds the 14 screws as it finds machine screws.
- **Length:** rule C sizes them from the stock inch lengths. A wood screw's thread goes at least 3·d into the holding piece (typical, a screw in withdrawal; the Wood Handbook's 7·d is a joint's full lateral load, which a 25mm top can't give). That makes each one a 1-1/4in screw: 19mm through the button and 12.75mm into the top, the tip 12mm short of the top's face.
- **BOM:** the row reads `ASME B18.6.1 #8 pan head wood screw x 1-1/4in (31.75mm)`, 14 of them.
- **Movement:** the screws join each button to the top only, so the tongue stays free in the apron's groove and `wood.movement` passes as before.

Still open from finding 6: `wood.movement` still finds a tongue in its groove by bounding boxes, and the pegs' fit is not modelled.

## Follow-up: wood and timber round two (plan rev 2 item 12, 2026-10-28)

Spec: `docs/superpowers/specs/2026-10-28-aicad-wood-timber-round-two-design.md` (its Outcome). This closes findings 2,
3, 4, 5, 9 and 10.

- **Finding 2 (dovetails, drawbores, wedges):** `wood.dovetail` (through and half-blind, the slope by species, the
  layout named in its check), `wood.mortise_tenon(drawbore=)` (a bought peg through holes offset 1.5mm toward the
  shoulder) and `wood.mortise_tenon(through=True, wedged=True)` (two kerfs, two wedges, the mortise flared 1:8).
- **Finding 3 (the mortise cut exactly to the tenon):** a blind mortise now runs 2mm past its tenon (`extra=`), and
  `routed=True` rounds the mortise's ends and the tenon's edges to match. The table's eight mortises are routed and
  42mm deep for their 40mm tenons.
- **Finding 4 (two tenons in one leg):** `wood.checks` fails two tenons that collide or come within 0.5mm, naming
  `wood.tenons_meet(j1, j2, how="mitre"|"shorten")`. The table's tenons pass each other by 9.9mm.
- **Finding 5 (movement in plan only):** `wood.movement` moves the top in its thickness (0.54mm, from the aprons it
  rests on) and moves every solid-wood holder too, each about its own glued joints or pins. A real finding: each
  breadboard swells about its pegs into the top's shoulder by 0.1mm, so it now stands 0.6mm off it (the field is
  shortened to keep the table 1800mm long). Each tenon reports its own movement across its glue line (0.84mm, under
  the 1mm `wood-tenon-width` warning). Cup is read for each board (`wood_rules.cup`, a typical model from memory) and
  warns `wood-cup` over 1mm unless `wood.movement` holds the board flat; the table's quartersawn and riftsawn boards
  don't cup.
- **Findings 9 and 10 (no optimiser, one sawing per part):** `sawn` may be a tuple, one per board, with
  `board_widths=`; the width moves by the sum of its boards and `wood-mixed` names the step at each glue line. The fab
  pack lays every blank on the boards a yard sells (`[wood] stock`, defaults 150/200/250mm by 2.4/3.0/3.6m) and writes
  "Boards to buy" and `wood/boards.svg`. The table needs 5 boards: 54.3 bd ft for 37.5 in the cut list (74% yield),
  59.7 to buy with 10% for defects (was 48.8 with a flat 30%: the old figure was low). The top's five boards come from
  three boards, so they are not grain-matched; the legs' 12/4 board yields 46% because the shortest board sold is
  2.4m.

The table builds with 11 checks passing and no warning, in about 26s in the cloud box (about 10s before; the
movement check now slices in three axes). Still open: finding 6's pegs' fit, finding 8 (remembered data), finding 11
(the exploded overlap), resawing, colour and figure matching, and grades and prices.
