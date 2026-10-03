# Machining parts: decision rules

From the construction-conventions research (§9 machined flanges, §10
bearing housings, §11 general CNC design for manufacture, cross-cutting
finding 4) and the M2c woodwork-casework guide's note on CNC in wood, which
this replaces. Bearing seats and screw clearances are `fitting-parts`; a
flange's or a motor face's sizes are `working-to-a-standard`.

## Stock

- A part starts as a piece of stock: plate or flat bar (a thickness: 6, 8,
  10, 12, 15, 20mm are common, typical), round bar (a diameter), or a
  block. Choose the stock first, and let one size of the part be the
  stock's, so that face is not machined.
- Leave a little more stock than the part where a face must be machined
  flat or square (about 1 to 2mm a side, typical), and say so.

## Setups and reach

- The cutter comes down from above. Every side the part must be cut from is
  a setup: unclamp, turn, re-clamp, re-zero, each costing time and
  accuracy. Put as many features as possible on one face; one or two
  setups is the aim, three at most.
- An undercut (a feature under an overhang, a groove on a pocket's wall)
  needs a special cutter (a T-slot or a lollipop cutter): name it, or
  change the shape.
- A deep feature needs a long, thin tool that chatters: keep pockets
  shallow, holes no deeper than they must be.

## Inside corners and pockets

- Every **vertical inside corner** keeps the cutter's radius. Draw it about
  1.3 times the cutter's radius (the tool then sweeps an arc rather than
  stopping in the corner) and at least a third of the cavity's depth: a
  6mm end mill, a 4mm corner.
- The **floor's** corners (between a wall and the floor) are as the end
  mill leaves them: square with a flat end mill, rounded with a bull-nose
  one. Only the vertical corners must be round.
- **A square part that must seat** in a pocket (a square tenon, a panel, a
  square nut) cannot: cut **dog-bones** (a hole of the cutter's diameter at
  each corner, reaching past the corner) or **T-bones** (the same, off one
  side), or round the mating part's corners to match. aicad has no
  dog-bone feature: `Holes(cutter, depth, at=corners).through(floor)`.
- A pocket is no deeper than about 4 times its narrowest width; deeper than
  6 times is a special job.

## Walls

- At least 0.8mm in metal and 1.5mm in plastic; thin walls vibrate and
  chatter. Thicker is cheaper: the cutter can take bigger cuts.

## Holes and threads

- Drill standard sizes; a hole of an odd size is milled (slower) or needs a
  special drill.
- **A tapped hole** is drilled at the tap drill size, about the screw's
  diameter less its pitch (ISO coarse: M3 2.5mm, M4 3.3mm, M5 4.2mm, M6
  5.0mm), then tapped. Give it 1.5 times the diameter of thread at least,
  about 3 times for a strong joint in aluminium; a blind tapped hole is
  drilled deeper than its thread. Prefer M6 and up in production; M2 is
  possible.
- aicad has no threads: model the tap drill, name the thread on the port
  (`self.port("gearbox", self.tapped_holes, hardware=M4)`) and in the
  docstring, and keep the pitch as a param with its source (ISO 261).
- **A clearance hole** is ISO 273's: `clearance(M5)` with the project's
  `[fits] clearance` at 0mm, since a drilled hole comes out at its size.
- **A head below the surface**: a counterbore, two `Holes` at the same
  `at=` (the head's, about 0.4mm wider than the head and 0.2mm deeper than
  it is tall, typical; then the clearance hole through), or a countersink,
  `Chamfer(d, edges_between=(face, holes.wall))`. Leave about 3mm of
  material under a counterbore.
- **A bolt circle**: holes straddling the centre lines (none on them),
  `Holes(d, at=polar(n, r, start=180*deg / n))`.
- **Slots** where a part must line up (a pillow block's base, a motor
  plate): about 1.5 times as long as they are wide, square to the
  direction it must move (`Sketch.slot`).

## Tolerances and fits

- The shop's default holds about ±0.1mm. Tighter costs more: give it only
  to fits (a bearing bore H7, a dowel hole, a locating face), state each
  one, and leave every other size alone.
- aicad has no tolerance model: state a fit in a `check()` (its name says
  the fit, `"608 seat: H7, 22.000 to 22.021mm (SKF)"`) or the docstring.
- A bearing seat is at the bearing's outside diameter, H7, with a shoulder
  and a corner smaller than the bearing's chamfer (`fitting-parts`).

## Edges

- Break every outside edge, a 0.2 to 0.5mm chamfer or round, so it does
  not cut hands and does not burr: `Chamfer(0.5*mm, edges_of=self.plate.end)`.
- The outline's vertical outside corners can be any radius (the cutter goes
  round them); a round there is cheap and kinder to hands.

## Turned parts

- A round part (a flange, a hub, a collar, a spacer, a knob) is turned on a
  lathe: its outline is one half-section revolved, `Revolve(Sketch.path(...)
  .on(Datum.axial("+z")))`, so every step, chamfer and groove is a segment
  of one profile.
- Features off its axis (a bolt circle, a flat, a keyway) are milled or
  drilled after: `Holes(..., at=polar(...))`, a cut on a datum.
- A shaft hub is about 2 to 2.4 times the bore across and 0.6 to 1.2 times
  it long (steel, typical).

## Wood on a CNC router

- The same corner rule: a router bit leaves its radius in every inside
  corner, so a square tenon or panel will not seat in its pocket: cut
  dog-bones at the corners, or round the mating part's corners to match.
- Sheet goods (plywood, MDF) come in stock thicknesses (6, 9, 12, 18mm,
  typical; measure yours, plywood runs under its name): use them as they
  are. Joints are `making-joints`.
