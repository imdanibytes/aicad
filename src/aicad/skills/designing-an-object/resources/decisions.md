# Decision rules for any design

From the construction-conventions research (cross-cutting findings 1 to 5)
and the M2 practice runs, where agents built models that worked but were not
the conventional design.

## The order of decisions

1. **The load.** Where does the force come from and where does it go? Name
   it on a port with `load=`. It decides the brace, the fixings and, for a
   printed part, the orientation (research, cross-cutting finding 1).
2. **The structure.** The pieces a maker would cut, buy or print, one `Part`
   each. Compare with the skill that covers the object.
3. **The joints and fixings.** Each place two pieces meet gets a named joint
   or fixing. End grain does not glue: a plain glued butt corner is a
   beginner's default, not a design (finding 3).
4. **The holes and openings.** Size each from the part that goes in it, never
   as a round number (finding 4): a hole spec (`hole.clearance()`,
   `hole.insert()`, `hole.bore()`: `aicad help holes`), `fit()`, a `Plug`.
5. **The look.** Only after the above.

## Choosing between options

| if | prefer |
|---|---|
| two options carry the load equally | the one with fewer pieces and fixings |
| one option is printed across its layers under load | the other, or a different orientation |
| one option needs a tool the user does not have | the one their tools can make |
| the user named a style | that style, with the conventional joint for it |
| the cheaper option leaves out a convention (a brace, a groove, a joint) | the conventional one, unless the user asked for cheap and you say so |

When options differ in structure, build both and compare them (a render
each, `aicad measure` of mass and size) before choosing. `-o` in `aicad
compare` overrides only `Length` and `Angle` params (and a catalog type by
name): a structural option (`-o corner=finger`) is `unknown-param`. Write it
as a subclass in a second file (`class Fingered(Box): corner = "finger"`) and
pass both files to `compare`. An option that cannot build stays out of
`parts/`, since `aicad test` builds every file there.

## What counts as evidence

| claim | evidence |
|---|---|
| a size the user gave | `aicad measure` of it on the built model |
| a rule aicad does not measure | a `check()` with the rule and its source in its name, computed from the model (never `check("...", True)`) |
| bought-in hardware (hinges, a stay, anchors) | a `buy(...)` row with its size, count and `why`, in `checks()` |
| an orientation (which way up, which side out) | a render, and a port's `load=` the lints read |
| two parts fit | `no_interference`, `gap`, `fits` |
| a lint is wrong here | the measured reason, in `allow(..., on=port, reason=...)`; `on=[a, b]` for several, `on=a, with_=b` for one corner, break-out or overlap between two (the diagnostic's `subject` names what it flags) |

## Bought-in hardware

Hinges, lid stays, wall anchors, screws and cleats bought by the metre are
named, not checked. Declare each with `buy(designation, qty, why=...)` in
`checks()`: what, its size or rating, and how many
(`yield buy("50mm brass butt hinge", 2, why="the lid, mortised")`;
`yield buy("soft-close lid stay", 1, why="for a 3 to 5kg lid")`;
`yield buy("5 x 50mm wood screws", 4, why="into studs")`). It adds a row
to the bill of materials `aicad export FILE --format fab` writes, its source
`declared`, and is no check. A `check("a lid stay is fitted", True)` is
always true: it proves nothing, and reads as evidence it is not. A `check()`
computes its result from the model's numbers (a hinge's distance from the
end, a mortise's depth against the leaf's thickness).

A fastener the catalog lacks (a bed bolt, an anchor) is still modelled as
its holes: a `buy` row names it, and the parts carry the holes it
needs, sized from a custom `Bolt(..., clearances=...)` and `clearance()` of
it, or `fit(d, "clearance")` (`fitting-parts`). Leaving the holes out
because the screw is only "named" leaves the joint with nothing to screw.

## Which way a load points

`load=` points **into the face**: it is the force the mating part puts on
that face, in the part's own axes.

- `"down"` on a face something rests on: a shelf's top, a box's floor, the
  standoff tops a board sits on, a bracket's arm.
- `"up"` on the underside of a part that rests on something: a board's
  underside on its standoffs, a box's walls' bottom edges on the floor.
- `"up"` on a face held against a wall: the wall holds the part up through
  its screws, along the face (a bracket's back, a cleat's wall strip).
- A board on standoffs: its underside `"up"`, or the case's standoff tops
  `"down"`: the same interface from either side. State it on one of them.

The face must really bear there: another part touches it, or it is where
the floor or wall is (the assembly's outside). A load on a face that bears
on nothing (a bottom panel raised between the walls, loaded "up" as if it
stood on the floor) is the lint `load-unsupported`: state it where the
parts touch.

## Loads on closures and free-standing objects

- **A lid or cover resting on its box** needs no `load=`: its seat is a
  closure, not a payload or a support. If you state one, point it into
  each face: the box's rim `"down"` (the lid rests on it); the lid's seat
  as modelled (a lid modelled plate down, its seat on the plate's top, and
  turned over onto the case by its joint) `"down"` in its own axes.
- **A free-standing object** (a box on the floor, a rack on a shelf) may
  state where it rests, `"up"`, on the faces that actually touch the
  floor: the walls' bottom edges of a box whose bottom sits in grooves, the
  feet or plinth of a cabinet; never a bottom panel raised above the
  floor, which nothing outside reaches. It need not state any: with no
  bracket, hook or cleat, nothing but its own weight bears, and the
  `loads` item is answered "free-standing, none stated". A wall with no
  face of its own on its bottom edge (a board whose bottom edge is a side
  of one `Extrude`) is ported there by that side (`self.board.side["-v"]`)
  or left unstated. Loads square into their faces (a box on the floor, a
  board on its standoffs) do not list `mounting-and-bracing`; a load across
  its face (a part hung on a wall) does.
- **A context part** (a wall, a stud or a floor modelled only to show where
  the object goes) follows the same rule: its load is the force the object
  puts on it, so a wall a bracket hangs on takes `"down"` on its front face
  (along the face, as the bracket's own back takes `"up"`). Or state none on
  a context part: it is not made.

## Loads on a hole pattern

A hole-pattern port (`self.port("fixings", self.screws, hardware=M4)`) is
where the screws go; it takes no `load=` (`bad-port`). The load at that
interface goes on a face port beside it, the face the holes pass through
and that bears on the mating part: a wall plate's back, `load="up"`; a
board's underside on its standoffs, `load="up"` (the standoffs hold it up;
or the case's standoff tops, `load="down"`). Joint by the pattern; let the
lints read the face.

## Departures

A departure from a skill's convention is allowed when the user asked for it
or the object differs from the skill's (a hook is not a shelf bracket). Say
which item, what the model does instead, and why, in the docstring and in
the answer.

**The user's numbers win over a rule of thumb.** When a size or layout the
user gave breaks a skill's typical value (brackets 400mm apart under an
800mm shelf, against an end overhang of a quarter of the span), model what
they gave, do not write a `check()` that fails against their own numbers,
and state the departure and what it risks in the docstring and the answer;
offer the conventional value as an option (`aicad compare` of the two).
