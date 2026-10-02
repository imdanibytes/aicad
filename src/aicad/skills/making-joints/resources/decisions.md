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
  out with `meeting()` and `Cut`, or say so). Tails on the front and back.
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

## Sliding lids

- Grooves near the top of the two long walls and the back; the front wall is
  lowered to the grooves' bottom so the lid passes over it.
- The lid is a flat panel in narrow grooves, or rebated on three edges to
  leave a tongue, or bevelled (10 to 15deg). Its grain runs the way it
  slides. Give it clearance: a lid that fits exactly jams in humid weather.
- In the kit: `wood.groove(wall, lid, clearance=0.15*mm)` for each of the
  three walls, and a `check()` for the tongue's thickness against the groove.

## Writing a joint out

A joint the kit lacks (a dovetail, a lock mitre, a stopped dado) is
`meeting(a, b)` and `Cut(a, by=...)` in the assembly: the kit's calls are
exactly these, recorded. Name it in the docstring.
