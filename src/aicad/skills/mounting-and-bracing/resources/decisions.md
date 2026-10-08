# Mounting and bracing: decision rules

From the construction-conventions research (§5 shelf brackets, §7 printed
parts, cross-cutting finding 1) and the M2 practice runs, where every
attempt at a printed shelf bracket modelled it upside down.

## The structure of a bracket

- A **vertical leg** screwed flat to the wall, ideally into a stud.
- A **horizontal arm** whose top face is flat, level, and directly under the
  shelf. The shelf **rests on the arm**.
- A **diagonal brace** (or a solid gusset) in the space **below** the arm,
  from low on the leg up and out to the arm, near its outer end.
- In use the top wall screw is in tension (pulled out of the wall), the
  leg's foot presses on the wall, and the brace is in compression.
- The hypotenuse faces down and out. The shelf never rests on the brace,
  and the triangle is never above the shelf.

## When a brace is needed

- A shelf deeper than about 150mm, or loaded beyond light decor: a brace or
  gusset. A bare L bends at its corner.
- Wood: a glued and screwed triangle with a 45deg brace, or a solid corbel.
- Metal L: the long leg along the shelf for a narrow, heavily loaded shelf;
  the long leg on the wall for a deep, light one.
- Printed: a solid gusset web, not a slim strut; a fillet at the inside
  corner; a boss round each screw hole.

## Printed parts under load

- Print **on its side**: the L and the brace in the bed's plane, so the
  bending load runs along the layers. Standing up, the inside corner is
  loaded across the layer lines and snaps there.
- A hook prints on its side too, its curve in the bed's plane.
- PETG or better for a lasting load: PLA creeps and softens.
- Walls before infill: more perimeters (4 to 6) before more infill.
- All of this is FDM's (fused layers are weak across them). An SLS or MJF
  part (`process = "sls"`) is near-isotropic, typical: the service decides
  its orientation, so say so instead of choosing one; `load-across-layers`
  runs only on fdm parts.
- In aicad, either model it as mounted and say the way it prints
  (`print_direction = (0, 1, 0)` on its class, or the project's `[fdm]
  print_direction`), or model it as it prints and give the load in its own
  axes. `load-across-layers` warns when a loaded port's load runs within
  45deg of the print direction (unless it only presses a column onto the bed).

## Fixings

- Into studs; at least two screws per bracket, the top one as high as
  possible, within about 15mm of the arm's top (typical).
- **When the 15mm rule meets the screw head**: the head must clear the arm
  (its underside and any fillet in the corner), and the head clearance wins:
  put the top screw as high as the head allows, say so in the docstring, and
  check both numbers (`check()` of the screw's height above the arm's
  underside against the head's radius plus the fillet). A thinner arm or a
  smaller corner fillet brings it back within 15mm.
- **The user's layout against a rule of thumb** (brackets 400mm apart under
  an 800mm shelf, so the ends overhang half the span against the typical
  quarter): the user's numbers win. Model what they asked for, keep the
  rule as a `check()` only if they agree to change, and otherwise state the
  departure and its consequence (the overhang sags or tips sooner) in the
  docstring and the answer.
- **One part on two supports** (a shelf on two brackets): a part is placed
  once. Joint the shelf to one bracket's arm, place the second bracket on
  the shelf (`joint(self.shelf.underside, self.bracket_b.arm,
  offset=(...))`, or `.at()` from the first), and check the second contact
  with `gap(self.shelf.underside_port, self.bracket_b.arm_port,
  at_most=0.01*mm)`. Offsets are in the anchor port's frame, from its face's
  centre: `aicad help frames` has a worked joint.
- Screws in plasterboard alone do not hold a shelf: name rated anchors.
- Brackets at stud centres; no more than about 800mm apart; the shelf's
  overhang past the end bracket no more than about a quarter of the span.
- The shelf is screwed to the arm from below (or clipped), so it cannot
  slide or tip off.

## Hanging a cabinet or rack

- A **French cleat**: two strips with a 45deg bevel; the wall strip screwed
  into studs, its bevel facing up and toward the wall; the cabinet's strip
  hooks over it. Or a **hanging rail** across the top of the back, screwed
  into the studs through the rail.
- **The cleat's profile**: the wall strip is low at the wall and high at the
  front; its top is the 45deg bevel, rising its own thickness from the wall
  face to the front face. Drawn on a plane square to its length (u out of
  the wall, v up), with `t` its thickness and `h` its front height:

      profile = (Sketch.path(start=(0*mm, 0*mm))
                 .line_to((t, 0*mm), key="foot")
                 .line_to((t, h), key="front")
                 .line_to((0*mm, h - t), key="bevel")  # up and toward the wall
                 .close(key="wall"))

  The cabinet strip is the same profile turned over: its bevel faces down
  and away from the wall, sitting on the wall strip's, its flat face glued
  and screwed to the cabinet's back (or to a rail behind it).
- **Its ports and loads**, like a bracket's leg and arm:
  - the wall strip's **wall face**: `self.port("wall", ...side["wall"],
    load="up")`, the wall holding it up through its screws;
  - the cabinet strip's **flat face on the cabinet**: `load="down"`, the
    cabinet hanging from it;
  - **no load on either 45deg bevel**: a load on a 45deg face is what
    `load-on-brace` warns of. If you load one anyway, accept it narrowly:
    `self.allow("load-on-brace", on=bevel_port, reason="the cleat's bevel
    bears by design")`. A port on a bevel with no `load=` is fine: `gap()`
    measures between ports, so port each bevel to check that they meet
    (`gap(self.wall_strip.bevel, self.cabinet_strip.bevel, at_most=...)`).
  - **A context part** (a wall, a stud, a plasterboard sheet modelled to
    show where the object goes) follows the same rule: its load is the force
    the object puts on it. A bracket hangs on the wall, so the wall's front
    face takes `load="down"` (in the wall's axes, if it is turned); or state
    no load on a context part at all, since it is not made and carries no
    lints worth reading. The object's own wall face keeps `load="up"`.
  A loaded port is an interface to the world, so it needs no joint (no
  `unused-port`).
- Never screws through a thin back panel alone: the back pulls off its
  rebates.

## Alternatives

A concealed floating-shelf rod bracket, or slotted standards and brackets:
name them in the docstring, with their rating.
