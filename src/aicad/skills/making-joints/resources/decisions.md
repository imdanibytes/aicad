# Which joint, where

From the construction-conventions research (§1 boxes, §2 carcasses, §3
frames) and the woodwork-casework guide (M2c), which these rules replace.

## Box and drawer corners, by tools and skill

- Hand tools, or a beginner with a table saw: **rebate**, glued, plus brads
  or pins.
- A table saw and a jig: **finger (box) joint**, the strongest easy corner,
  for its large long-grain glue area.
- A show piece where end grain should be hidden: **mitre** with splines or
  keys. A plain glued mitre is weak (end grain to end grain).
- A skilled maker, an heirloom: **dovetail** (not in the kit yet: write it
  out with `meeting()` and `Cut`, or say so). On a drawer the tails are on
  the sides and the pins on the front (and back): pulling the drawer by its
  front then cannot draw the joint apart.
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
- A top flush with the sides' top sits in a **rebate** across each side's end
  (a dado at a board's end is a rebate: the kit says so).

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
- **Jar lift**: the headroom above a jar (the shelf to the next shelf's or
  the top's underside, less the jar's height) is at least the rail's height
  above the shelf, so a jar lifts straight over the rail; with less, say
  that a jar is tilted out over it (a `check()` either way).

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
  "distance(box.lid.top, box.left.inside)"` shows the same number.
- **A finger notch** to slide it by: a shallow scoop or slot near the lid's
  front edge, across the grain, no deeper than about half the lid's
  thickness, typical (a through slot weakens a thin lid). Or a small knob,
  or the lid left proud of the front wall. Cut it in the lid (an `Extrude`
  cut on its top face) and state its depth in a `check()`.

## Hinged lids and doors

aicad has no hinge or stay parts yet: model the lid and the box and the
hinges' mortises, and name the hardware (hinges, stay) in the docstring and
the bill of materials.

- **Butt hinges** (a pair, or three on a tall door): the usual for a box lid
  or a cabinet door. Which faces the leaves lie on:
  - one leaf in a mortise in the **back wall's top edge**, the other in a
    mortise in the **lid's underside**, along its back edge; each mortise
    as deep as the leaf is thick, so the lid closes flush;
  - the **knuckle** just behind the back wall's outside face, its centre on
    the joint line between the back's top and the lid's underside, so the
    lid turns clear of the back;
  - never a leaf screwed into the **lid's edge**: a plywood edge is end-on
    plies, and its screws split them (as do screws in any thin edge); never
    both leaves flat on the outside of the back;
  - set in from each end by about the hinge's own length, typical.
  Cut the mortises as `Extrude(..., cut=True)` on the back's top face and
  the lid's bottom face, and measure where they are.
- **A piano (continuous) hinge**: a long lid that must not twist or sag (a
  chest, a toy box, a lid wider than about 600mm, typical), or thin stock a
  butt hinge's screws would split. Surface-mounted, no mortise.
- **A lid stay** (a support) on any lid that opens upward and stays open,
  so it cannot slam or fall back: a friction or soft-close stay on a toy
  box or a chest, where it matters for fingers. Mount it so it does not
  foul the box's contents; its rating matches the lid's weight.
- **Check**: the leaves' mortises are on the back's top edge and the lid's
  underside (measured), the lid clears the back wall as it turns (the
  knuckle's centre on the joint line, at or just behind the back face), and
  the hinges and the stay are named in the docstring and the bill of
  materials (a `check("...", True)` proves nothing: see designing-an-object).

## Writing a joint out

A joint the kit lacks (a dovetail, a lock mitre, a stopped dado) is
`meeting(a, b)` and `Cut(a, by=...)` in the assembly: the kit's calls are
exactly these, recorded. Name it in the docstring.
