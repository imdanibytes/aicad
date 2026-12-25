# Designing for FDM: decision rules

From the construction-conventions research (cross-cutting finding 1, §7
functional printed parts) and the fdm-enclosures design guide
(docs/sources/design-guides/fdm-enclosures.md: its structure,
rules of thumb, "In aicad" notes and its desk holder), which these rules
replace. The enclosure itself is `housing-electronics`; holes sized from a
screw, an insert or a bearing are `fitting-parts`.

## Orientation

- **Decide it first, from the load.** Layers bond more weakly than a line of
  plastic holds together: a part is two to four times weaker across its
  layers. Turn the part so its main bending or pulling runs along them.
- **On its side**: a hook, a clip, a bracket, a stand, a C clamp: the curve
  or the bend lies in the bed's plane. Printed flat or upright, a hook
  snaps along a layer at its bend.
- **A flat face down**: every part needs one large flat face on the bed.
  Put down the face that must be flat, or the one that must look best (the
  bed's face is the smoothest).
- **A knob, a cap, a handle with a blind bore from its base**: print it
  face down, so the bore opens upward and its roof is not a bridge; the
  face on the bed comes out flat and smooth, and the grip ribs stand
  upright. A groove or a mark in that face would then bridge instead: base
  down, with the bore's short roof allowed on the bore alone, is as good
  (`examples/knob`).
- **A tall thin peg or post** that takes a side load lies down; standing, it
  snaps at a layer.
- **Not for looks or "no supports" alone**: the beginner's mistake is to
  choose the orientation that needs no support, not the one that carries
  the load.

## Overhangs and the bed

- A face that faces down more than 45deg from vertical needs support. Draw
  a 45deg chamfer or cone under a ledge instead of a flat underside, or turn
  the part so the ledge stands up.
- The first layer squashes out (elephant's foot): a 0.4 to 0.5mm chamfer
  round the bed face hides it, so a part sits flush and its edge is clean.
- **Bottom edges are chamfered, top edges may be filleted.** A fillet
  round the bed face's edge starts flat against the plate, so its first
  layers overhang and curl; a 45deg chamfer there prints clean. Edges
  facing up (the top face's) take any fillet, since each layer sits on the
  one below.

## Holes and round tops

- A round hole's top half is not a bridge: it is an overhang that steepens
  to flat at its very top. Up to about 5mm across it prints fine; wider, it
  sags.
- **A hole across an upright wall over 5mm** gets a teardrop (a round hole
  with a 45deg point on top) or a pointed top (45deg sides), pointing up
  the print direction, which prints without support. In a part printed on
  its side, up the print is sideways in use: say so, and turn the sketch on
  its face (`turn=`) so the point runs up the print. A spec hole
  (`Holes(hole.clearance(M4))`, `hole.pilot`, a round `hole.panel` such as `PANEL_M12`, a round
  `hole.bore`) whose axis lies across the print is cut as a teardrop
  already, its sides at `max_overhang`, its point clipped 1.2·r above the
  centre (`aicad help holes`). A D across the print (`hole.panel(PANEL_M8)`
  in an upright wall, a D-bore) turns its flat up the print and rises in
  the teardrop's sides to it: the flat is a short bridge the lint leaves
  out, so it needs no `allow()`. Draw a teardrop only for a hole no
  hardware sizes (a cable's, the example's):

      def teardrop(d):
          r = d / 2
          c = r * math.sqrt(0.5)
          return (Sketch.path(start=(-c, c)).arc_to((c, c), through=(0 * mm, -r))
                  .line_to((0 * mm, r * math.sqrt(2))).close())

- **A connector's or a vent's opening**: a pointed top too (`Plug(point=)`,
  `housing-electronics`), not a flat roof and an `allow()`.
- **A hole that must stay round** (a heat-set insert, a press-fit pin) runs
  upright in the print, or stays 5mm across or less (a spec hole across
  the print keeps round with `Holes(..., teardrop=False)`).
- A blind hole from the bed has a flat roof: print the part the other way
  up, or end the hole in a 45deg cone.

## Bridges

- A flat roof spanning between two walls prints when short: about 10mm with
  ordinary settings, more with good part cooling.
- aicad has no bridge-length rule yet (M3a, with the printer's profile):
  `potential-overhang` warns on any flat roof. Prefer a pointed top. Where
  the roof must stay flat (a standard's step, a slot's roof), allow it on
  that feature only, with the span in the reason:
  `self.allow("potential-overhang", on=self.slot, reason="an 8mm bridge, under the typical 10mm")`,
  and a `check()` of the span. Never a whole-part `allow()`: it hides every
  overhang added later.

## Nut traps and their print orientation

- `hole.nut_trap(M3)` is a hex pocket 5.8mm across flats (ISO 4032's
  5.5mm + [fits] nut 0.3mm) and 2.9mm deep (the nut's 2.4mm + 0.5mm), the
  screw's clearance bore on through it (`fitting-parts`;
  `screw_fits(M3, L, through=..., into=<the trap>)`).
- **Top-loaded**, the pocket opening on the face away from the bed: it
  needs nothing; the nut drops in from above.
- **Drilled up from the bed face**, the pocket's floor prints as a ceiling:
  the trap leaves its one-layer bridge over the bore (`roof="bridge"`, the
  default; on FDM only), drilled out with the screw's drill after printing.
  `roof=None` leaves it open (a bridge the printer manages).
- **Across a horizontal axis** (drilled into an upright wall), the hex's
  flat faces up the print: its roof is a short bridge, not a point.
- **A captive nut**, buried in the part, gets its slot to slide in by:
  `hole.nut_trap(M3, slot="+v", inset=4 * mm)`, the slot in the drilled
  face's frame, stopping where it first comes out (`until="all"` on the
  `Holes` runs it through everything that way), its pocket `inset` below the face; the
  hex's flats turn to the slot's sides so the nut slides in. A slot that
  opens upward, away from the bed, prints with no overhang.

## Walls and ribs

- Walls at least the project's `min_wall`: 1.2mm (three lines of 0.4mm) is
  the usual minimum; 2mm where a screw, an insert or a clamp's load goes
  through the wall.
- **Uniform**: a thick block prints slowly, shrinks unevenly and warps.
  Where a wall must be stiffer, add ribs: 0.8 to 1.2mm (2 to 3 lines) and
  at least `min_wall`, so 1.2mm at the default 1.2mm `min_wall` (0.8mm only
  in a project whose `min_wall` is 0.8mm), and no thicker than the wall.
  (Injection moulding's "rib half the wall", against sink marks, would fail
  `min_wall` here.)
- Strength comes from walls before infill: more perimeters (4 to 6) before
  more infill. `mass()` and `holds_ok` read them from `[fdm] walls`, `infill`
  and `skin`: set those to what the slicer is set to.
- A standard's deliberately thin feature (a Gridfinity lip's 0.7mm wall) is
  checked on its own, `min_wall(0.7*mm, on=self.lip)`, and allowed narrowly
  (`allow("thin-wall", on=self.lip, reason=...)`), never by lowering
  `[fdm] min_wall` for the project.

## Hollows over a solid base

- A bin, a holder, a pot, a block of tool pockets: the body, then one
  pocket cut down from the top that stops above the bed, so the floor is
  solid and the walls rise from it:
  `Extrude(Sketch.rect(w - 2*wall, d - 2*wall).on(self.body.end), height - floor, cut=True)`.
- Not a `Shell`: it offsets every face, so it hollows a foot, a base or a
  stepped profile too.
- A screw through such a wall goes in from inside: `Holes(...).through(
  self.pocket.side["+v"])` (the back wall's inner face), countersunk with
  a flat head's own seat: `Holes(hole.clearance(M4_FLAT,
  seat="countersink"), at=[...]).through(self.pocket.side["+v"])`.

## Rounded corners

- `Sketch.rect` and `Box` are square. A rounded rectangle is a `Sketch.path`
  with `.fillet(r)` at each corner and `close(fillet=r)` at the start:
  `Sketch.path(start=(-x, -y)).line_to((x, -y)).fillet(r).line_to((x, y)).fillet(r).line_to((-x, y)).fillet(r).close(fillet=r)`.
- A stepped, tapered profile with rounded corners (a Gridfinity-style foot)
  is a ruled `Loft` of such sections on `Datum.offsets` levels; the aicad
  repository's docs/guide/modelling.md builds one.

## Snaps and flexing parts

- A snap beam, a clip's jaws, a snap-in cable slot: the flexing part lies in
  the bed's plane, so it bends along the layers. If it must flex across
  them, halve the strain it may take.
- Taper the beam from root to tip; fillet its root (half its thickness or
  more); make it about 5 times as long as its root is thick (single
  source).
- A snap-in slot is narrower than what snaps in; its jaws flex outward in
  the bed's plane.
- aicad does not compute a beam's strain: state the formula's result in a
  `check()` (root strain 1.5·t·y/L² under the material's allowance).

## Materials

- **PLA**: stiff, easy, for room-temperature parts that do not flex; it
  creeps under a constant load (a hook in PLA sags over months).
- **PETG**: tougher, for snaps, clips, hooks, warm or outdoor use.
- **Nylon (PA)**: for snaps used many times.

## Strength across the layers
A printed part holds about half its in-plane strength across its layers (bond tests 0.3 to 0.55; ABS and ASA without
an enclosure 0.3). Orient a part so its bending runs in the layers: a tower that bends under a belt prints on its
side, a tab that a screw pulls lies in the bed's plane. holds_ok() reads each member and tab along or across its part's
print direction; a part touching a motor runs near 50C, where PETG keeps about half and PLA nothing (ABS or ASA
there). `aicad help structure` has the allowables and their sources.

## Larger than the bed: fdm.split
A plate longer than the bed is cut into pieces joined by half-laps, each piece its own printed part:

    self.base = fdm.split(BasePlate(), at=[xyz(x=0 * mm)], seam="lap", screws=M3_FLAT, pitch=30 * mm)

The overlap is three times the plate's thickness; the screws run through the upper ply into nut traps in the lower;
odd pieces print upside down so every tongue lies on the bed. Too large both ways, cut both axes in one call
(`at=[xyz(x=0 * mm), xyz(y=0 * mm)]`); a piece is not split again. A plate too thin for a screw to stay inside it
(under 8.5mm for M3), or cuts too close together or to an end, are refused, naming what fits. Each piece keeps the
plate's holes that lie on it: give them as `xyz(x=..., y=...)` points, and name them on their piece
(`self.base[1, 0].x_mount`; `self.base.holding("x_mount")` is the piece; naming them on another piece says which
holds them). A seam is a weak joint:
its lever is about half the plate's thickness, so put it where the moment is small (away from a belt loop's towers),
or bridge it with a rib; holds_ok() names "the couple across this seam" (aicad help fdm).

## In aicad

- `process = "fdm"` in `[project]` (or on a part's class) turns on the fdm
  lints: `thin-wall`, `potential-overhang`, `exceeds-build-volume` and
  `load-across-layers`. A bought-in part in the same project says
  `process = "none"`.
- `[fdm]` in `project.toml`: `nozzle`, `min_wall`, `max_overhang`,
  `max_round_top`, `build_volume` and `print_direction` (the build
  direction in the parts' axes, `[0, 0, 1]` by default). `min_wall()` and
  `max_overhang()` in `checks()` read them.
- `print_direction` on a part's class (`(0, 0, -1)`, a lid printed plate
  down) overrides the project's for that part and its children (L1); an
  ancestor's is read in each child's own axes (not turned with it): set it
  on the part that prints.
- `exceeds-build-volume` measures the part as modelled against
  `build_volume`, axis by axis: model it in the orientation it prints, or
  split it.
- `allow(code, on=feature, reason=...)` for a genuine misfire only, in the
  part that owns the feature; change the geometry first.
