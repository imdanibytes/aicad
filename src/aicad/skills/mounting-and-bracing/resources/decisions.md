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
- In aicad, either model it as mounted with `[fdm] print_direction` set to
  the way it prints, or model it as it prints and give the load in its own
  axes. `load-across-layers` warns when a loaded port's load runs within
  45deg of the print direction (unless it only presses a column onto the bed).

## Fixings

- Into studs; at least two screws per bracket, the top one as high as
  possible, within about 15mm of the arm's top.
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
- Never screws through a thin back panel alone: the back pulls off its
  rebates.
- State the load at the hanging interface (the cleat's face, `load="down"`).

## Alternatives

A concealed floating-shelf rod bracket, or slotted standards and brackets:
name them in the docstring, with their rating.
