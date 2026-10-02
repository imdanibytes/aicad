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
   as a round number (finding 4): `clearance()`, `fit()`, `insert_hole()`, a
   `Plug`.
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
each, `aicad measure` of mass and size) before choosing.

## What counts as evidence

| claim | evidence |
|---|---|
| a size the user gave | `aicad measure` of it on the built model |
| a rule aicad does not measure | a `check()` with the rule and its source in its name |
| an orientation (which way up, which side out) | a render, and a port's `load=` the lints read |
| two parts fit | `no_interference`, `gap`, `fits` |
| a lint is wrong here | the measured reason, in `allow(..., on=port, reason=...)` |

## Departures

A departure from a skill's convention is allowed when the user asked for it
or the object differs from the skill's (a hook is not a shelf bracket). Say
which item, what the model does instead, and why, in the docstring and in
the answer.
