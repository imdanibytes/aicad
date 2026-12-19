# Machining parts: decision rules

From the construction-conventions research (§9 machined flanges, §10
bearing housings, §11 general CNC design for manufacture, cross-cutting
finding 4) and the woodwork-casework design guide's note on CNC in wood
(docs/sources/design-guides/), which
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

## Workholding and datums

- Every setup holds the part by something: a vice's jaws on two parallel
  faces, clamps on a flange, a plate screwed down through holes that are
  cut later, or tabs left in the stock when the outline is profiled. Say
  which faces are clamped in each setup, and keep a feature off them (a
  vice cannot grip a face that is being cut).
- Plate stock is clamped by its own sides before the outline is profiled;
  leave a margin (about 5mm a side, typical) or tabs, and say so.
- Name a **datum** for each setup: the face the part sits on (on parallels
  in the vice) and every depth is measured from. A plate's datum is its
  underside, the stock's own face.
- A **pillow block or bearing housing**: the base is the datum; it is
  machined flat, and the bore is bored parallel to it (in the same setup,
  or located from it), at a **shaft height** stated in the docstring and a
  param (the base to the bore's centre). Its base slots run across the
  shaft (Holes and threads, below).

### A setups paragraph, worked

A pillow block for a 12mm shaft, milled from 25mm aluminium plate (base
60mm wide and 10mm thick, shaft height 25mm). Write the paragraph in the
docstring, one entry per setup: what is clamped, the datum, what is cut.

> Setups. **1**: the plate lies flat on parallels set clear of the bore and
> the profile, gripped by its two long sides in the vice (a 5mm margin each
> side, outside the profile); datum the plate's underside; cutter down from
> the top face for the profile, all round except two 5mm tabs, and the 12mm
> bore, through. **2**: the block stands on its base in the vice, gripped by
> its two flat faces (the plate's top and underside); datum the base's
> underside, the shaft height measured up from it; cutter down for the two
> 6.5mm slots through the base. No feature is cut through a clamped face:
> in 1 the jaws hold the margin that the profile leaves out, in 2 they hold
> the flat faces and the slots lie in the base's top, at least 5mm in from
> them; the bore opens in those faces but was cut in 1, before they were
> gripped.

Check it the way a machinist would: for each setup, the faces the jaws or
clamps touch carry no feature cut in that setup, and the cutter reaches every
feature of that setup from above.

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
- **A part that is already rounded** seats without them if its corner
  radius is at least the pocket's: state the mating part's radius (given or
  measured) and check it against the pocket's (the example's gearbox foot).
- **A recess or a locating pocket**: a pocket that clears its part (0.5mm a
  side) is a recess and needs no fit; something else locates the part (its
  screws, dowels). A pocket that itself locates the part is a fit, and its
  size carries one (`tolerances`).
- A pocket is no deeper than about 4 times its narrowest width; deeper than
  6 times is a special job.

## Walls

- At least 0.8mm in metal and 1.5mm in plastic; thin walls vibrate and
  chatter. Thicker is cheaper: the cutter can take bigger cuts.

## Holes and threads

- Drill standard sizes; a hole of an odd size is milled (slower) or needs a
  special drill. The standard sizes are ISO 273's clearance holes
  (`clearance()`: M3 3.4mm, M4 4.5mm, M5 5.5mm, M6 6.6mm, medium), the tap
  drills below, and otherwise whole or half millimetres (`resources/numbers.md`).
- **A tapped hole** is drilled at the tap drill size, about the screw's
  diameter less its pitch (ISO coarse: M3 2.5mm, M4 3.3mm, M5 4.2mm, M6
  5.0mm, M8 6.8mm), then tapped. Give it about 1.5 to 2 times the diameter
  of thread in aluminium (about 1 to 1.5 times in steel): the first few
  threads carry most of the load, so more adds little; a blind tapped hole
  is drilled deeper than its thread. Prefer M6 and up in production; M2 is
  possible.
- **Chamfer a tapped hole's entry** (a 90deg countersink a little over the
  thread's diameter, typical: `Chamfer(0.5*mm, edges_between=(face,
  holes.wall))` for M4) so the tap starts square and the first thread does
  not burr up above the face.
- A machined tapped hole stays cosmetic: `Holes(hole.tapped(M4))` cuts the
  tap drill (d − P, 3.3mm) and names the thread (M4x0.7) in its spec
  (`hole.tapped(M4, modelled=True)` models it, class 6H, when a render needs
  it); name it on the port too (`self.port("gearbox", self.tapped_holes,
  hardware=M4)`) and in the docstring.
- **A clearance hole** is ISO 273's: `Holes(hole.clearance(M5))`, nominal
  (5.5mm) on a cnc part, since a drilled hole comes out at its size
  (`clearance(M5)` needs `[fits] clearance = "0mm"` for the same).
- **A head below the surface**: `hole.clearance(M5, seat="counterbore")`,
  DIN 974-1's diameter (M3 6mm, M4 8mm, M5 10mm, M6 11mm, from the
  standard) and the head's height + 0.2mm deep; or a flat head's
  countersink, `hole.clearance(M5_FLAT, seat="countersink")` (ISO 10642,
  90deg). Leave about 3mm of material under a seat (the `under seat`
  check only asks for the profile's `min_wall`).
- **A bolt circle**: holes straddling the centre lines (none on them),
  `Holes(d, at=polar(n, r, start=180*deg / n))`.
- **Slots** where a part must line up or be adjusted (a pillow block's
  base, a motor plate): a slot lets the part move along its length, so it
  runs in the direction of adjustment. A pillow block is lined up across
  its shaft, so its base slots run across the shaft axis (research §10); a
  belt-tensioning plate's run along the belt. At least 1.5 times as long as
  they are wide (`Sketch.slot`, `along=` its direction).

## Tolerances and fits

- The shop's default holds about ±0.1mm. Tighter costs more: give it only
  to fits (a bearing bore, a dowel hole, a locating face), state each one,
  and leave every other size alone.
- **A bearing's outer ring pressed in** (a stationary housing in
  aluminium): about M7/N7, roughly 0 to −28µm for a 22mm bore (M7 0 to
  −21µm, N7 −7 to −28µm, for 18 to 30mm). A 608's outer ring is itself 0
  to −9µm, so an **H7** bore (22.000 to 22.021mm) against it is a slide or
  transition fit, not a press fit: use H7 only for a seat the ring slides
  into (held by a shoulder and a cover or circlip), or for a dowel's hole.
- **Set the project's `[fits]` to the machined fits.** The defaults are a
  printer's (`press` −0.1mm, `close` +0.15mm); a cnc project sets
  `press = "-0.015mm"` (inside M7 and N7 from 18 to 50mm) and
  `close = "0.01mm"` (inside H7), so `fit(BEARING_608, "press")` is
  21.985mm and `fit(BEARING_608, "close")` 22.010mm (the example's
  `project.toml`; `aicad catalog BEARING_608` in the project prints them).
  `[fits]` is one allowance for every diameter: check it against the band
  at each size you use.
- aicad has no tolerance model: state a fit in a `check()` (its name says
  the fit, `"608 seat: N7, 21.972 to 21.993mm (pressed outer ring)"`) or
  the docstring.
- A bearing seat is at the bearing's outside diameter, with a shoulder and
  a corner smaller than the bearing's chamfer (`fitting-parts`).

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
