# Assemblies and build order, round two (plan rev 2, item 2)

Goal: assemblies that read like real assembly, and a build order that can take apart the objects aicad has. Sources:
the shed (findings 2, 9), the valve (8, 12), the table (1), the chair (4), the bike (8), the LEGO house (9), the
reducer (9) and the router's buildability gap 4.

## 1. Riders

`Assembly.ride(rider, on=host)`, in `build()`: `rider` rides on `host` (an O-ring in its piston's groove, a bolt in its
link). Both are parts of the assembly (direct children, or exported up to one). `aicad.core.part.riders_on(parts)` reads
them, transitively. Readers:

- `fluid.passages`/`walls` `moved=`: each moved part's riders get its shift (unless listed themselves).
- `mech`: a motion's moving parts (`carrying`: a `Slide`, a `Swing`) and a `Linkage` link's members carry their riders,
  so strokes, poses (`Linkage.to`, `render --animate`) and `reach(at=)` positions move them.
- `build_order`: a rider comes off with its host (`states._companions`) and is never a step of its own (it is listed
  "with" its host's step).

## 2. Rides that bear

`mech.Linkage(rides=[(a, b)])` pairs touch by design at one pose (a stop against the rail it bears on). They were left
out of the sweep everywhere; now each is swept over the whole range except the run of samples at a range end where
the pair touches (its bearing pose) and the interval next to it. A touch anywhere else fails as any pair's does.
`RigidSweep.bears`: the pair indices so treated.

## 3. Kit joints across sub-assemblies

`framing.nail`, `notch` and `trim`, and the weld kit, accept a part exported up from a sub-assembly
(`self.front.sole`, after the wall's `self.port("sole", self.sole)`). The kit records it by its path below the calling
assembly; a cut (a notch's or trim's tool) is placed in the calling assembly's axes by composing the sub-assembly's
`.at()` placement with the member's. The member a notch or trim cuts stays a direct child (a cut is its assembly's).
The checks read the members as built, so they need nothing more. Wood joints, which are meetings between direct
children, stay within one assembly.

`examples/shed` becomes a floor and four wall panels (each its own assembly, framed flat and stood up) nailed to the
floor and each other, and the roof at the top level, birdsmouthed onto the side walls' exported top plates. Its build
order is the erection order: floor, walls, rafters and ridge, ties, gable studs.

## 4. Build-order rules

- A thread's envelope is a tube from its minor diameter out, not a solid: a thread on a hollow part left its bore
  closed, so nothing could come out through it (the valve's body and bonnet).
- A part that stands on nothing is ground only when its bottom is the assembly's lowest (`_holds_up`): a washer pushed
  up into a socket no longer holds the body up.
- Seals ride their grooved part (`ride`), so they come off with it; a stuck seal's message names `ride`.
- Steps say how a part goes on (`Step.how`): nailed, glued, welded or tied to the parts its kit joints join it to
  (an anchor nailed to the two it ties); screwed into or onto (a modelled thread or a ball nut: into for the male
  part), slid onto or into a rail, slid along a rod, turned into mesh; held by no screw, "fitted to" a part whose bore
  it touches (the graph's touch: aicad tells neither a press fit from a close one nor which is the rod); and
  `step_note(..., how=)` for what aicad can't see (heated on, shimmed), which wins.
- A carriage slid onto a rail notes its dummy rail (the strip it ships on); a ball nut run onto its screw notes it
  ships on the screw or a sleeve (bought with its screw, the two go on as one unit). Notes, not a changed order: the
  router's orders keep their steps, so its pictures and pack numbers stay.
- A weldment (an assembly whose children are all one welded set) reads as its tack order: its steps say "tacked to",
  and its first step notes it is tacked in a jig, welded out, and goes on above as one unit. A welded group inside a
  larger assembly is not yet taken as one unit from the start.
- A glue-up taken off as one gets a bench order: from the member with the most joints in the group, each member
  glued to those already joined ("leg_1 and leg_2 to apron_e").
- Like steps are grouped in the fab pack's `build-order.md`: consecutive steps of the same BOM row with the same
  words (screws, way, how) and no notes print as one line, "2–5. 4 x P02 stud_0..stud_3 (...)", keeping the step
  numbers the pictures use.
- What holds a part up while it waits: a step resting on nothing fitted (no `supports`) whose bottom is over the
  lowest part's notes the later step that joins it ("hold or prop it until stop_head is on"), or that nothing
  modelled holds it.
- Compound moves: when the plan finds no straight order, it plans again with two-leg ways out tried for a part
  with no straight way (`states._two_legs`): lifted along one of its candidate ways as far as that way's sweep was
  clear, then slid out square to it; `verify` reads the same (`compound=`). A step that needs one says "in two moves:
  along -x, then 5.9mm along -z". Not for a part riding a guide; the exploded view still moves it along its last leg.

## 5. Not done here

Wood joints between sub-assemblies (meetings), bent or turning paths, flexing parts, and fixtures beyond a note.

## Outcome

Done 2026-10-28, pushed straight to master (no PR, by Daniel's rule). What landed is §1 to §4 as written, with these
readings:

- **Checked on the objects.** The valve's build order runs again (8 steps, about 40s in the cloud; it was stuck after
  123s): body, seat, pad, the guide with its two rings, the spring, the piston with its ring, the bonnet "screwed onto
  body", the washer. The shed's is the erection order (40 steps at the top, each wall sole, studs, top plate). The
  chair's fold passes with its stops swept. The router's eight orders keep every step (its pictures and pack numbers
  stay), now with verbs and the dummy-rail and ball-nut notes, and run in about 60s. The table's glue-up prints its
  bench order; the bike's frame and fork read as tack orders.
- **Verbs.** "fitted to" for a rod in a bore: the graph's touch tells neither a press fit from a close one nor which
  part is the rod, so "pressed" is left to `step_note(how=)`. A step held by screws takes no touch verb.
- **Ball nuts** get a note, not a joined step: making the nut ride its screw would change the router's order and its
  numbering, for a reading the note gives.
- **Compound moves** run only when the plan is otherwise stuck (so the objects that already pass pay nothing), never
  for a part riding a guide, and the exploded view shows the last leg only.

Carry-overs:
- A LEGO course grouped by level: like steps print as one only when they are consecutive, and the plan's tie-break
  (support first, then volume) interleaves courses; the house's 257 steps print as 170 lines.
- A welded group inside a larger assembly taken as one unit from the start (only a whole-assembly weldment reads as a
  tack order).
- Wood joints between sub-assemblies; bent or turning paths; a shaft tilted in; fixtures beyond a note.
- The reducer's order (its finding 9: a planner's, not a fitter's) was not re-read here beyond its tests.
