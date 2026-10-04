# Reviewing a design: decision rules

How a stranger reviews a model: what to look at for each kind of object,
when a check's margin is right, and five habits (lenses) that find what
reading the code misses. A model can build and pass every check and still
be one a maker would turn back: the faults show when you measure the solid
and walk the object through its life, not when you read its code.

## What a stranger needs to see

| the object has | show | how |
|---|---|---|
| any shape | the whole, iso and front | `aicad render FILE --views iso,front` |
| a joint (a groove, a lip, a tenon, a joint between two parts) | a section square to the joint line, through the joint | `--section xy:20` through a groove's depth; `--section xz:0` through a lid's lip |
| an opening (a socket's mouth, a vent, a cable hole) | a section through its axis, and the mating part's envelope in it | `--section xz:<its y>`; `no_interference` with the plug |
| a fit (a lid, a drawer, a divider, a bearing) | the gap, measured, on each side that matters | a `gap()` between face ports, and `aicad measure` |
| a fastener | a section through its axis, head to tip | `--section` at the hole's centre, `--highlight` its wall |
| a part printed or machined | the way it is made: on the bed, or from each setup | `--views along-y` for a part printed on its side |

Name each view in the answer with what it shows. A view nobody looked at is
no evidence.

## When a check's margin is right

- **A check that compares params with params** (`self.a + self.b <
  self.c`) says the numbers agree; it says nothing about the solid. Prefer a
  `gap()`, a `min_wall()` or an `aicad measure` of the built model. Keep a
  params check only for what aicad cannot measure (a press fit's
  interference, a bought part's size), with the rule and its source in its
  name.
- **A check must be able to fail.** Override the param it guards past its
  limit (`aicad build FILE -o key=value`) and see it fail. A check that
  passes under any value guards nothing: rewrite it, or say why its margin
  is wide (a wall twice the minimum because a screw goes through it).
- **A margin follows the user's tolerance, not the code's.** A size the
  user gave is held to about what the process makes (a printed size to
  about 0.2 to 0.5mm, typical; `numbers.md`), not to 0.001mm, and not to
  10mm either.
- **An unsigned measure needs a partner.** A `gap()` or a `distance()` is
  the same whether a face is clear of another or has passed through it:
  pair it with `no_interference`, and break both.

## Lenses

Five habits. Each sits inside a Check item; none is an item of its own.

1. **Walk the object's life** (`objections`). How each part is made (each
   feature reached in a named setup, or printed the way the docstring says);
   how it goes together and is installed (each part reaches its place along
   a real path: lowered in, slid in, passed through a hole); how it is used;
   how it comes apart. Show a reach or a removal on the model: the thing
   modelled and its path measured, not argued. Example: a lid that slides in
   from one end needs that end open; measure the slot running out of the
   end face, rather than saying the lid "slides in".
2. **Follow every fastener end to end** (`evidence`, `objections`). Its
   head's seat is whole and flat, not running off a curved face; it clears
   each part it passes through; it ends in a thread, a nut or an insert; its
   length covers what it clamps plus the blind hole's depth, no more; its far
   end has nothing in its path. Example: a screw driven up through a base
   into a blind hole whose tip runs into a pocket cut from above, or into
   a cross hole drilled for another screw: measure from the hole's bottom
   to the nearest other cut, and shorten the screw or move the cut.
3. **Measure, do not read** (`sizes`, `evidence`). A wall is measured
   between features: each hole's, insert's and boss's wall to the nearest
   outside face and the nearest other cut, not taken from `min_wall()`,
   which reads the thinnest wall it finds, not the one under the screw. Each
   piece that carries or is carried has a port that states its load. A
   check that compares params with params is evidence of nothing about the
   model. Example: an insert's boss set 1mm from an outside wall leaves a
   web thinner than the boss's own wall; `aicad measure FILE
   "distance(part.inserts.wall, part.body.side[+u])"` shows it.
4. **The options' alternative** (`intake`). The option you compare must
   be one the user's words leave open. Example: when they ask for a part
   they can take out, a part glued in is no alternative; two ways of holding
   it removably are.
5. **Facts about bought parts** (`intake`, `evidence`). A bought part's
   size, layout or behaviour (a board's connector positions, a socket's
   release, a screw's head height, a bolt's thread length) comes from its
   datasheet or the catalog, named, never from memory. Example: a cap
   screw's head height, which sets a counterbore's depth, is read from ISO
   4762's table or `aicad catalog M4` (`head_h=4mm`), and the docstring
   names which.

## Handing the review to a sub-agent

- Give it the project's path, the user's words as they gave them, and this
  skill. Do not give it your reasoning: it should see the model as a
  stranger does.
- Ask for the six items, each with its evidence (a command and its result,
  a render's file, a line of code), and the objections, each answered or
  open.
- It edits nothing. It may build with `-o` overrides, render and measure,
  since none of those changes a file. You make the fixes and review again.
