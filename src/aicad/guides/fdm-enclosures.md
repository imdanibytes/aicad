+++
name = "fdm-enclosures"
title = "FDM printing: printed parts and enclosures"
summary = "How to design a part for FDM printing, from enclosures with standoffs, inserts and lids to brackets and holders, and how to model and check it in aicad."
processes = ["fdm"]
materials = []
+++
# FDM printing: printed parts and enclosures

An FDM printer lays a part down in layers of extruded plastic. Design the
part for that: the way it sits on the bed decides its strength, its
overhangs and its finish. Every number below is a typical value for a
0.4mm nozzle and PLA or PETG, from common printing practice, not a
standard: a test print on your own printer settles it.

## Structure

- **Print orientation first.** A part is weakest across its layers (they
  can split apart), strong along them. Turn the part so the load runs along
  the layers: a hook or a clip prints on its side, so its bend lies in the
  layers; a tall thin peg prints lying down.
- **A flat face on the bed.** Every part needs one large flat face to print
  on. Put the face that must look best, or the one that must be flat, down.
- **An enclosure** is three parts:
  - a **case**: an open box printed open side up, floor on the bed, with
    **standoffs** rising from the floor on the board's hole pattern;
  - a **lid**, printed plate down, with a **lip** that drops inside the
    case wall to locate it;
  - the **board**, a bought-in part on the standoffs, fastened by its
    mounting holes.
- **Uniform walls.** Keep every wall about the same thickness. A thick block
  prints slowly, shrinks unevenly and warps; where a wall needs to be
  stiffer, add **ribs** rather than thickening it.
- **A solid base under a hollow** (a bin, a holder, a pot): the body, then
  one pocket cut down from the top that stops above the bed, so the floor
  is solid and the walls rise from it.

## Joinery and fasteners

- **Heat-set inserts** in **bosses**: a brass insert pressed in with a
  soldering iron gives a metal thread that survives many screwings. The
  boss is a cylinder round the hole; the catalog's `insert_hole(M3_HEATSET)`
  gives the hole's diameter (the designed melt-in size) and the insert's
  own length as its depth, so add the extra depth yourself (below).
- **Screws through clearance holes**: `clearance(M3)` is the ISO 273 hole
  plus the project's `[fits] clearance` allowance, so a printed hole comes
  out the right size.
- **A lid with a lip** inside the case wall. Fasten it with screws through
  clearance holes in the lid into inserts in corner bosses that rise to
  the rim, or with snap features (a bump on the lip into a groove in the
  wall); a snug lip alone only holds by friction.
- **Snap fits**: a short cantilever with a hook at its end, printed in the
  plane of the layers so it bends along them. Across the layers it snaps.
- **Press fits**: a pin or bearing pressed into a bore made a little small,
  `fit(8*mm, "press")` (the project's `[fits] press` allowance; calibrate it
  with a test coupon).
- **Countersinks** for flat-head screws: a `Chamfer` on the edge between the
  face and the hole's wall, `Chamfer(d, edges_between=(face, holes.wall))`.

## Rules of thumb

All typical, for a 0.4mm nozzle:

- **Walls** at least 2–3 perimeters: 1.2mm (three lines of 0.4mm) is the
  usual minimum, and 2mm for an enclosure that is handled and screwed.
- **Overhangs** up to 45deg from vertical print without support. Beyond
  that, add a chamfer (45deg) instead of a horizontal ledge, or turn the
  part.
- **Bridges** (a flat, horizontal span between two supports) print cleanly
  when short: up to about 10mm with ordinary settings, longer with good
  part cooling.
- **Holes in an upright wall.** A round hole's top half is not a bridge: it
  is an overhang that steepens to flat at its very top. Up to about 5mm
  across, a round top prints fine; larger, give the hole a teardrop or a
  pointed top (45deg sides), which prints without support. Only a flat
  roof bridges.
- **Holes print undersize** (the plastic flows inward): a 3mm hole prints
  about 2.8mm. `clearance()` absorbs this through the project's
  `[fits] clearance` allowance (0.2–0.3mm is typical).
- **A boss** keeps about 2mm of wall round the insert's outside: an M3
  insert is about 4.5–5mm across, so an 8–9mm boss. The insert's hole runs
  about 1mm deeper than the insert, to take the plastic it displaces.
- **A lid's lip** is 0.2–0.3mm clear of the wall on each side, so it drops
  in without forcing.
- **Ribs** are at least 2–3 perimeters thick (about 0.8–1.2mm), ideally a
  whole number of line widths, no thicker than the wall they stiffen, and
  never below the part's `min_wall`. (The "half the wall" rib of injection
  moulding, against sink marks, would fail `min_wall` here.)
- **The bed edge** gets a 0.4–0.5mm chamfer: the first layer squashes out
  (elephant's foot) and the chamfer hides it.
- **An insert's hole stays blind**: leave at least one wall's thickness of
  floor under it, or the melted plastic pushes through.

## In aicad

- `process = "fdm"` in `[project]` (or on a part's class). The project's
  `[fdm]` section sets `nozzle`, `min_wall`, `max_overhang` and
  `build_volume`; the `thin-wall`, `potential-overhang` and
  `exceeds-build-volume` lints run on fdm parts only. A bought-in part
  (the board) says `process = "none"` and names its own material.
- **Model each part in its print orientation**, bed face on z = 0. The
  project's `[fdm] print_direction` sets the build direction for every
  part; a per-part print orientation is not in aicad yet, so a part that
  prints another way up must be modelled that way up, or its overhang
  warnings will be wrong.
- **The case** is a `Box`, a `Shell` opening its top, then the standoffs,
  one `Cylinder(...).on(floor).at_each(...)` pattern on the board's hole
  spacing, and the inserts as one `Holes(*insert_hole(...)).through(
  self.standoffs.top)`. Shell first, then the rest: a pocket cut before the
  `Shell` and deeper than the wall grows a skin of its own (a shallower one
  thins the wall there instead), and where two such pockets lie within
  about twice the wall of each other (a row of vents) the offsets collide
  and the Shell fails.
- **Hollow above a solid base with one pocket, not `Shell`.** `Shell`
  gives one skin thickness everywhere, so it would hollow a foot or a base
  too (it follows every step and chamfer). Cut one pocket down from the top
  instead: `Extrude(Sketch.rect(...).on(self.body.end), height - floor,
  cut=True)`.
- **The board is jointed by its hole pattern**, a port on its `Holes`:
  `joint(self.case.board, self.pcb.mount, turn=0*deg)`. A rectangle of
  holes fits at 0 and 180deg, so say which. The lid is jointed on the rim,
  `joint(self.case.rim, self.lid.seat)`.
- **Vents and openings** in a wall are a `grid` pattern of cuts with a
  pointed top drawn with `Sketch.path` (45deg sides, the `pointed()` helper
  below): `Extrude(pointed(3*mm, 6*mm).on(wall).at_each(grid(6, 1, 6*mm,
  0*mm)), wall + 1*mm, cut=True)`. A cut overshoots the wall into the
  cavity, so no face of the cut lies on a face of the body. A round top
  wider than about 5mm draws `potential-overhang`, rightly; a narrower one
  prints fine, so its warning is a misfire (a pointed top avoids both). The
  point's sides sit exactly on the usual 45deg limit: with a stricter
  `max_overhang`, make the point steeper. The lint does not catch a large
  round `Holes` through an upright wall (it reads one normal per curved
  face), so apply the teardrop rule by design.
- **Countersinks**: `Chamfer(d, edges_between=(plate.top, holes.wall))`.
- **`allow()` is for a genuine lint misfire**, not a fix: change the
  geometry first. `self.allow("potential-overhang", reason="...")` covers
  the whole part and every part below it, so a real overhang added later
  is accepted too; the warning stays visible, with your reason.
- **Faces and their u, v.** Offsets on a face run along its u and v; read
  them in `aicad help frames` (MCP: `aicad://reference/frames`). On a
  `Box`, `front` has n -y, u +x and v +z.

### A board enclosure

A case for a 65 × 30mm board with an M3 hole in each corner on a
58 × 23mm spacing: four standoffs with heat-set inserts, six pointed vents
in the front, an opening for the board's USB-C socket in the left wall,
and a lid whose lip, a 1.6mm ring, drops inside the wall. Everything is
sized from the board. The lid here locates by its lip alone; to screw it
down, add corner bosses with inserts up to the rim and clearance holes in
the lid.

```toml project.toml
[project]
process = "fdm"
material = "petg"

[fdm]
nozzle = "0.4mm"
min_wall = "1.2mm"  # three perimeters at 0.4mm
max_overhang = "45deg"

[fits]
clearance = "0.3mm"  # added to every clearance() hole

[materials.fr4]  # the circuit board's glass-epoxy
density = "1.85g/cm3"
```

```python
"""A printed case for a 65 x 30mm board with an M3 hole in each corner on a
58 x 23mm spacing: the board on four standoffs with heat-set inserts, a row of
vents in the front, an opening for the board's USB-C socket in the left wall,
and a lid whose lip, a ring, drops inside the wall."""
from aicad import (M3, M3_HEATSET, Assembly, Bolt, Box, Cylinder, Extrude, Holes, Insert, Length, Part, Shell, Sketch,
                   check, deg, fits, grid, insert_hole, joint, min_wall, mm, no_interference)


def corners(dx, dy):
    return [(u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


def pointed(width, height):
    """An opening in an upright wall: a width x height rectangle about the origin
    with a 45deg pointed top, which prints without support (a flat top is a bridge)."""
    w, h = width / 2, height / 2
    return Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h)).close()


class Pcb(Part):
    process = "none"  # bought in, not printed
    material = "fr4"
    width: Length = 65 * mm
    depth: Length = 30 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 58 * mm
    hole_dy: Length = 23 * mm
    bolt: Bolt = M3

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        # the board's real 3.2mm M3 holes: it is not printed, so no clearance() allowance
        self.holes = Holes(3.2 * mm, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        self.port("mount", self.holes, face=self.board.bottom, hardware=self.bolt)


class Case(Part):
    """An open box printed floor down, the standoffs on its floor."""

    width: Length = 75 * mm
    depth: Length = 40 * mm
    height: Length = 23 * mm
    wall: Length = 2 * mm
    standoff: Length = 7 * mm
    boss_d: Length = 9 * mm  # about 2mm of wall round the insert's outside
    hole_dx: Length = 58 * mm
    hole_dy: Length = 23 * mm
    socket_at: Length = 12 * mm  # the USB-C socket's centre above the bed
    insert: Insert = M3_HEATSET

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(corners(self.hole_dx, self.hole_dy))
        d, length = insert_hole(self.insert)  # the catalog's depth is the insert's own length
        self.inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)  # 1mm more for the displaced plastic
        # each cut overshoots the wall into the cavity, so no face of a cut lies on a face of the body
        self.vents = Extrude(pointed(3 * mm, 6 * mm).on(self.body.front, offset=(0 * mm, 3 * mm))
                             .at_each(grid(6, 1, 6 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        # the opening admits the plug's metal shell, not its moulding: the socket must reach to within about
        # 1mm of the outside face (or overhang the board edge), or the plug cannot seat
        socket = (0 * mm, self.socket_at - self.height / 2)  # left face: u -y, v +z, origin at its centre
        self.usb = Extrude(pointed(10 * mm, 4 * mm).on(self.body.left, offset=socket), self.wall + 1 * mm, cut=True)
        self.port("board", self.inserts, hardware=self.insert)
        self.port("rim", self.cavity.rim)

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)


class Lid(Part):
    """A plate with a lip, a ring, that drops inside the case wall; printed plate down."""

    width: Length = 75 * mm
    depth: Length = 40 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm  # four lines at 0.4mm

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        inside = Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall)
        self.lip_pocket = Extrude(inside.on(self.lip.top), self.lip_depth, cut=True)  # a ring, not a slab
        self.port("seat", self.plate.top)


class Enclosure(Assembly):
    wall: Length = 2 * mm
    gap: Length = 3 * mm  # board edge to inner wall
    standoff: Length = 7 * mm
    headroom: Length = 12 * mm  # above the board

    def build(self):
        self.pcb = Pcb()
        width, depth = self.pcb.width + 2 * (self.gap + self.wall), self.pcb.depth + 2 * (self.gap + self.wall)
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(width=width, depth=depth, height=board_top + self.headroom, wall=self.wall,
                         standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         socket_at=board_top + 1.6 * mm)  # a USB-C socket's centre, about 1.6mm above the board
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # a rectangle fits at 0 or 180deg: say which
        joint(self.case.rim, self.lid.seat)

    def checks(self):
        yield fits(self.pcb, inside=self.case, margin=2 * mm)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)


__main_part__ = Enclosure
```

### A printed holder

A desk tool holder that screws to a wall through its back: one pocket cut
down from the top stops 2mm above the bed, so the floor is solid; two
countersunk holes go through the back wall from inside; the bed edges are
chamfered.

```toml project.toml
[project]
process = "fdm"
material = "petg"

[fdm]
min_wall = "1.2mm"

[fits]
clearance = "0.3mm"
```

```python
"""A desk tool holder, screwed to a wall through its back: printed open side
up, one pocket cut down from the top that stops 2mm above the bed, so the
floor is solid; two countersunk screw holes through the back wall."""
from aicad import M4, Chamfer, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm


class Holder(Part):
    width: Length = 80 * mm
    depth: Length = 50 * mm
    height: Length = 90 * mm
    wall: Length = 3 * mm
    floor: Length = 2 * mm

    def build(self):
        self.body = Extrude(Sketch.rect(self.width, self.depth), self.height)
        inside = Sketch.rect(self.width - 2 * self.wall, self.depth - 2 * self.wall)
        self.pocket = Extrude(inside.on(self.body.end), self.height - self.floor, cut=True)
        back = self.pocket.side["+v"]  # the back wall's inner face
        self.screws = Holes(clearance(M4), at=[(-20 * mm, 25 * mm), (20 * mm, 25 * mm)]).through(back)
        self.countersinks = Chamfer(2 * mm, edges_between=(back, self.screws.wall))
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.start)  # against the first layer's flare

    def checks(self):
        yield min_wall()
        yield check("solid floor", self.floor >= 2 * mm)
        yield check("the countersinks leave the back wall", 2 * mm < self.wall)


__main_part__ = Holder
```

## Checks

- `min_wall()`: every wall at least the project's `[fdm] min_wall`
  (heuristic: opposite flat faces, as the `thin-wall` lint).
- `fits(self.pcb, inside=self.case, margin=2*mm)`: the board lies inside the
  case and stays 2mm from every wall; the standoff tops it is jointed to
  are left out.
- `no_interference(self.lid, self.case)` and `no_interference(self.lid,
  self.pcb)`: the lid's lip clears the wall and the board's components.
- `check()` for what aicad does not measure, with the rule in its name:
  `check("the insert holes stay blind over a wall-thick floor", ...)`,
  `check("solid floor", floor >= 2*mm)`.
- `aicad measure parts/holder.py "distance(holder.pocket.end,
  holder.body.start)"` is the floor's thickness.
- Render the case alone (`aicad render parts/enclosure.py --part case`) and
  a section through the standoffs (`--section yz:29`) to see the board on
  its standoffs and the lid's lip inside the wall.
