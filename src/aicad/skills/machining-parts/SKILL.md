---
name: machining-parts
description: Use when a part is milled or turned on a CNC machine (process cnc), in metal, plastic or wood, from a plate, a bracket or a pillow block to a flange or a hub: start from stock, reach every feature in few setups, round inside corners to the cutter (or dog-bone them), keep pockets shallow and walls thick enough, drill standard and tapped holes, break the edges, and give tight tolerances to fits only.
---

# Machining parts

A milled part is cut by a round, spinning cutter that comes from a few
directions, usually the top, out of a piece of stock. That decides its
shape: every vertical inside corner keeps the cutter's radius, a pocket is
as deep as the tool reaches, a feature on another side is another setup,
and a round part is turned. Design for the cutter, and the part costs less
and comes out as drawn.

## Check

- [ ] stock: The docstring names the stock the part is cut from (a plate's or a bar's thickness, a round bar's diameter), and a check() keeps the part's sizes within it.
- [ ] setups: Every feature is reached from as few sides as possible (one or two setups, named in the docstring); nothing needs a cutter under an overhang (an undercut) unless a special cutter is named.
- [ ] inside-corners: Every vertical inside corner of a pocket, slot or step is rounded, about 1.3 times the cutter's radius and at least a third of the cavity's depth (typical), in a check(); where a square part must seat, dog-bone reliefs instead.
- [ ] pocket-depth: Every pocket is no deeper than 4 times its narrowest width, and every drilled hole no deeper than about 4 times its diameter (10 times at most), typical, each in a check().
- [ ] walls: Walls are at least 0.8mm in metal and 1.5mm in plastic (typical): min_wall(t) in checks() (min_wall() alone reads [fdm]).
- [ ] holes: Holes are standard drill sizes; a tapped hole is its tap drill (the screw's diameter less its pitch, for ISO coarse threads) with at least 1.5 times the diameter of thread, and the thread is named on the port's hardware= and in the docstring (aicad has no threads).
- [ ] heads: A screw head that must sit flush or below is counterbored (two Holes at one at=) or countersunk (a Chamfer on the hole's edge), with about 3mm or more of material left under it.
- [ ] tolerances: Only fits carry a tolerance tighter than the shop's default (about ±0.1mm, typical): a bearing bore (H7), a dowel hole, a locating face; each is stated in a check() or the docstring with its fit, and nothing else is.
- [ ] edges: Outside edges are broken with a 0.2 to 0.5mm chamfer or round (typical); a pocket floor's own corners may stay as the end mill leaves them.
- [ ] turned: A round part (a flange, a hub, a collar, a spacer) is turned: a Revolve of its half-section, chamfered on its edges, with holes off its axis (a bolt circle) drilled after, Holes(at=polar(n, r)). Not applicable to a milled part.
- [ ] standard: A part made to a published standard (a pipe flange, a shaft, a motor's face) takes every dimension from it, as working-to-a-standard says. Not applicable otherwise.

## Decide first

| the feature | the convention | in aicad |
|---|---|---|
| a part from plate | the plate's stock thickness, profiled and pocketed from the top | `Extrude(outline, stock)` and cuts from `.end` |
| a round part | turned from bar: a half-section revolved | `Revolve(Sketch.path(...).on(Datum.axial("+z")))` |
| a pocket | inside corners at the cutter, 4 times its width deep at most | `Extrude(rounded_rect(...).on(face), d, cut=True)` (the example) |
| a square part seated in a pocket | dog-bones: a cutter-sized hole at each corner | `Holes(cutter, at=corners).through(floor)` (no dog-bone feature yet) |
| a screw into the part | a tapped hole: the tap drill, the thread named | `Holes(M4.d - 0.7*mm)`, `port(..., hardware=M4)` |
| a screw through the part | a clearance hole, ISO 273, no printing allowance | `clearance(M5)` with `[fits] clearance = "0mm"` |
| a head below the surface | a counterbore | `Holes(head_d + 0.4*mm, head_h + 0.2*mm)` then `Holes(clearance(...))`, same `at=` |
| a bolt circle | drilled, holes straddling the centre lines | `Holes(d, at=polar(4, r, start=45*deg))` |
| a bearing seat | an H7 bore at the bearing's outside diameter, a shoulder | `fitting-parts`; the fit in a `check()` |
| a base that must line up | slots, about 1.5 times as long as wide | `Sketch.slot(...)` cut |

Rules in `resources/decisions.md`; numbers in `resources/numbers.md`.

## Steps

1. **Name the stock and the setups.** Pick the stock (`resources/numbers.md`)
   and the sides the cutter comes from. Model the part so every feature is
   cut from those faces (`.end` of a plate is the top).
2. **Milled or turned.** A prismatic part is an `Extrude` of its outline,
   then cuts; a round part is a `Revolve` of its half-section, so its
   steps, chamfers and grooves are one profile.
3. **Pockets and slots.** Draw each pocket's outline with its corners
   rounded at the cutter (a `Sketch.path` with `.fillet(r)` at each corner,
   `close(fillet=r)`); keep it shallow. A square part that must seat gets
   dog-bones (`Holes` of the cutter's diameter at the corners).
4. **Holes.** Clearance holes from `clearance()`, with the project's
   `[fits] clearance` at 0mm (a drill cuts true). Tapped holes at the tap
   drill (`M4.d - 0.7*mm`), the thread named on the port's `hardware=`.
   Heads below the surface in counterbores.
5. **Edges and fits.** Break the outside edges (`Chamfer(0.5*mm,
   edges_of=self.plate.end)`). State each fit's tolerance in a `check()`;
   leave everything else at the default.
6. **Check.** `min_wall(0.8*mm)` (metal) in `checks()`; a `check()` for each
   rule aicad cannot measure (corner radius against the cutter, pocket
   depth, thread length), with the rule in its name. Measure the holes
   (`aicad measure FILE "plate.mount_holes.wall.diameter"`) and look through
   them: `aicad render FILE --section xz:0`.

## Sounds like

| the user says | they mean |
|---|---|
| "can I make a square pocket", "sharp inside corner" | a corner radius at the cutter, or dog-bones |
| "it's too expensive to machine" | fewer setups, default tolerances, standard holes, shallower pockets |
| "the screw head sticks up" | a counterbore or countersink |

More in `resources/sounds-like.md`.

## Known limits

- No CNC lints yet (M10a: tool reach, corner radii, pocket depth): each rule above is a `check()`.
- No threads, no tolerances, no dog-bone feature: name the thread, state the fit, draw the reliefs as `Holes`.

## Resources

- `resources/decisions.md`: stock, setups, corners, pockets, holes and threads, fits, turned parts, wood on a router.
- `resources/numbers.md`: the rules of thumb, with sources.
- `resources/sounds-like.md`: a user's words, and the machining rule they mean.
- `example/`: an aluminium adapter plate, one setup: a pocket, tapped and counterbored holes.
- `working-to-a-standard` (read it by name): a part made to a published standard.
