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
  boss is a cylinder round the hole, `hole.insert(M3_HEATSET)`: the
  insert's hole, blind, 1mm deeper, printed 0.2mm over, its wall checked.
- **Screws through clearance holes**: `hole.clearance(M3)` is the ISO 273
  hole plus the project's `[fits] hole` on a printed part (nominal on a
  drilled one), so a printed hole comes out the right size.
- **A lid with a lip** inside the case wall. Fasten it with screws through
  clearance holes in the lid into inserts in corner bosses that rise to
  the rim (the enclosure below), or with snap features (a bump on the lip
  into a groove in the wall); a snug lip alone only holds by friction.
- **Snap fits**: a short cantilever with a hook at its end, printed in the
  plane of the layers so it bends along them. Across the layers it snaps.
- **Press fits**: `hole.bore(8*mm, fit="press")`: the bore 0.1mm over the
  pin in CAD, so the print shrinks onto it (calibrate with a test coupon).
- **Countersinks** for flat-head screws:
  `hole.clearance(M3_FLAT, seat="countersink")`: the head's own 90deg cone,
  0.2mm below the surface.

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
  across, a round top prints fine; larger, give it a teardrop or a pointed
  top (45deg sides; a plain spec hole, `hole.clearance(M3)`, is a teardrop
  already, and a panel D, `hole.panel(PANEL_M8)`, turns its flat up). Only a
  flat roof bridges. A peg or rod in the air overhangs.
- **Holes print undersize** (the plastic flows inward): a 3mm hole prints
  about 2.8mm. The hole vocabulary adds `[fits] hole` (0.2mm) on FDM;
  `clearance()` adds `[fits] clearance` (0.2–0.3mm is typical).
- **A boss** leaves the insert's min_wall round its hole, which the hole
  checks itself (an M3: 1.6mm, so an 8mm boss round the 4.2mm hole). The
  insert's hole runs 1mm deeper than the insert, for the displaced plastic.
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
- **A board-edge connector reaches the outside.** A plug's moulding stops
  at the case's outer face, so the socket's front must come to within
  about 1mm of it (overhanging the board's edge if need be). Place the
  board by its connector end, not by one gap all round; the other edges
  take the room the bosses need.
- **Working to a standard** (Gridfinity, a baseplate, a rail): take every
  dimension from it, corner radii and clearances included, not from
  memory or a round number. The mating parts are made to it: a square
  corner where it has a radius stops a bin seating in its baseplate.

## In aicad

- `process = "fdm"` in `[project]` (or on a part's class). The project's
  `[fdm]` section sets `nozzle`, `min_wall`, `max_overhang`, `max_round_top`
  and `build_volume`; the `thin-wall`, `potential-overhang` and
  `exceeds-build-volume` lints run on fdm parts only. A bought-in part (the
  board) says `process = "none"` and names its own material.
- **Model a part in its print pose** (bed face on z = 0: the lid below,
  plate down), or as assembled with its class's `print_direction` saying
  how it prints (`(0, 0, -1)`: a lid modelled plate up), else `[fdm]
  print_direction`; the lints, `export --each` and `render --print` read it.
- **The case** is a `Box`, a `Shell` opening its top, then the standoffs,
  one `Cylinder(...).on(floor).at_each(...)` pattern on the board's hole
  spacing, and the inserts as one `Holes(hole.insert(M3_HEATSET)).through(
  self.standoffs.top)`. Shell first, then the rest: a pocket cut before the
  `Shell` and deeper than the wall grows a skin of its own (a shallower one
  thins the wall there instead), and where two such pockets lie within
  about twice the wall of each other (a row of vents) the offsets collide
  and the Shell fails.
- **Hollow above a solid base with one pocket, not `Shell`**, which would
  hollow a foot or a base too (it follows every step and chamfer):
  `Extrude(Sketch.rect(...).on(self.body.end), height - floor, cut=True)`.
- **The board is jointed by its hole pattern**, a port on its `Holes`:
  `joint(self.case.board, self.pcb.mount, turn=0*deg)`. A rectangle of
  holes fits at 0 and 180deg, so say which. The lid is jointed on the rim,
  `joint(self.case.rim, self.lid.seat)`.
- **Vents and openings** in a wall are a `grid` pattern of cuts with a pointed
  top drawn with `Sketch.path` (45deg sides, the `pointed()` helper below):
  `Extrude(pointed(3*mm, 6*mm).on(wall).at_each(grid(6, 1, 6*mm, 0*mm)),
  wall + 1*mm, cut=True)`, overshooting into the cavity so no face of the cut
  lies on the body's. A round top (a hole's D) or a `Fillet`'s round underside
  (its r) wider than `[fdm] max_round_top` (5mm) draws `potential-overhang`
  ("round top 12mm across; use a teardrop or pointed top"), a wide `Holes`
  too. A round underside is exempt only when small, on the plate and steep
  within r of it (a bottom edge's round), else it warns ("off the plate": a
  ball on a short post, a rod on a step; `allow()` it if it prints); a tilted
  rod warns once its steep band lifts past r, so its length counts. A cone (a
  drill point) is judged by its angle alone. The point's sides sit on 45deg:
  with a stricter `max_overhang`, make it steeper. A connector's opening too:
  `pointed(10*mm, 5*mm)`, not a flat roof and an `allow()`.
- **Rounded corners.** `Sketch.rect` and `Box` are square: a rounded
  rectangle is a `Sketch.path` with `.fillet(r)` at each corner and
  `close(fillet=r)` at the start. A stepped, tapered profile with rounded
  corners (a Gridfinity-style foot) is a ruled `Loft` of such sections on
  `Datum.offsets` levels; the aicad repository's docs/guide/modelling.md builds one.
- **A port on a face that a cut reaches** is refused once the cut splits
  the face (`reference-cardinality`): put the port on a `Datum.offset` at
  that level instead (the lid's `seat` below).
- **`allow()` is for a genuine lint misfire**, not a fix: change the
  geometry first. `self.allow("potential-overhang", reason="...")` covers
  the whole part and every part below it, so a real overhang added later
  is accepted too; the warning stays visible, with your reason.
- **Points and heights, not sums.** Give an offset as a point of the part,
  `offset=xyz(y=0*mm, z=h)`, not the face's (u, v) (`aicad help frames`),
  and the heights as one `Stack` (`aicad help layout`).

### A board enclosure

A case for a 65 × 30mm board with M3 holes on a 58 × 23mm spacing and a
USB-C socket at its left end: four standoffs with heat-set inserts, six
pointed vents, a pointed opening for the socket, and a lid whose ring lip
drops inside the wall, cut back round 8mm corner bosses, screwed through
clearance holes into the bosses' inserts. Everything is sized from the
board, placed by its socket end: 0.5mm from the left wall, so the socket
stands 1mm back from the outside; its long edges keep 8mm for the bosses.

```toml project.toml
[project]
process = "fdm"
material = "petg"

[fdm]
nozzle = "0.4mm"
min_wall = "1.2mm"  # three perimeters at 0.4mm
max_overhang = "45deg"

[fits]
hole = "0.2mm"  # added to every printed hole spec: hole.clearance(), hole.insert()

[materials.fr4]  # the circuit board's glass-epoxy
density = "1.85g/cm3"
```

```python
"""A printed case for a 65 x 30mm board with a USB-C socket at its left end: the
board on four standoffs with heat-set inserts, its socket end at the left wall; vents
in the front; a lid with a lip, screwed down into inserts in four corner bosses."""
from aicad import (M3, M3_HEATSET, Assembly, Bolt, Box, Cylinder, Datum, Extrude, Holes, Insert, Length, Part, Shell,
                   Sketch, Stack, check, deg, fits, gap, grid, hole, joint, min_wall, mm, no_interference,
                   USB_C, xyz)


def corners(dx, dy, x=0 * mm):
    return [(x + u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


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
    overhang: Length = 1.5 * mm  # the USB-C socket's front past the board's edge

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        # drilled, not printed: the bare ISO 273 close size
        self.holes = Holes(hole.clearance(self.bolt, "close"),
                           at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        self.socket = Box(7.4 * mm, USB_C.socket_w, USB_C.socket_h).on(  # a USB-C socket at the left end
            self.board.top, offset=(3.7 * mm - self.width / 2 - self.overhang, 0 * mm))
        self.port("mount", self.holes, face=self.board.bottom, hardware=self.bolt)
        self.port("plug", self.socket.left)


class Case(Part):
    """An open box printed floor down: standoffs for the board, bosses for the lid."""

    width: Length = 71.5 * mm
    depth: Length = 50 * mm
    height: Length = 23 * mm
    wall: Length = 2 * mm
    standoff: Length = 7 * mm
    boss_d: Length = 8 * mm  # 1.9mm round the insert's 4.2mm hole: its 1.6mm min_wall and more
    hole_dx: Length = 58 * mm
    hole_dy: Length = 23 * mm
    board_x: Length = 0 * mm  # the board's centre along x
    socket_at: Length = 12 * mm  # the USB-C socket's centre above the bed
    insert: Insert = M3_HEATSET

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy, self.board_x))
        inset = self.wall + self.boss_d / 2 - 1.5 * mm  # a boss in each corner, 1.5mm into both walls: no crevice
        at = corners(self.width - 2 * inset, self.depth - 2 * inset)
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(at)  # up to the rim
        self.inserts = Holes(hole.insert(self.insert)).through(self.standoffs.top)  # blind, 1mm deeper, wall checked
        self.lid_inserts = Holes(hole.insert(self.insert)).through(self.bosses.top)
        # each cut overshoots the wall into the cavity; the vents' points stay below the lid's 3mm lip
        self.vents = Extrude(pointed(3 * mm, 6 * mm).on(self.body.front, offset=xyz(x=0 * mm, z=self.height - 8 * mm))
                             .at_each(grid(6, 1, 6 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        socket = xyz(y=0 * mm, z=self.socket_at)  # on the left face, in the case's own axes
        self.usb = Extrude(pointed(10 * mm, 4 * mm).on(self.body.left, offset=socket), self.wall + 1 * mm, cut=True)
        self.port("board", self.inserts, hardware=self.insert)
        self.port("rim", self.cavity.rim)
        self.port("outside", self.body.left)

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)


class Lid(Part):
    """A plate with a ring lip, cut back round the case's bosses; printed plate down."""

    width: Length = 71.5 * mm
    depth: Length = 50 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm  # four lines at 0.4mm
    boss_d: Length = 8 * mm
    bolt: Bolt = M3

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        inset = self.wall + self.boss_d / 2 - 1.5 * mm  # the case's bosses
        at = corners(self.width - 2 * inset, self.depth - 2 * inset)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        inside = Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall)
        self.lip_pocket = Extrude(inside.on(self.lip.top), self.lip_depth, cut=True)  # a ring, not a slab
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_depth, cut=True)  # the lip clears the bosses
        self.screws = Holes(hole.clearance(self.bolt), at=at).through(self.plate.bottom)
        # the notches split plate.top, and a port must name one face: seat the lid on a datum at its level
        self.top_plane = Datum.offset(self.origin, self.thickness)
        self.port("seat", self.top_plane)


class Enclosure(Assembly):
    wall: Length = 2 * mm
    usb_gap: Length = 0.5 * mm  # the board's socket end to the inner wall
    end_gap: Length = 2 * mm  # its other end to the inner wall
    side_gap: Length = 8 * mm  # its long edges to the inner wall: room for the corner bosses
    standoff: Length = 7 * mm
    headroom: Length = 12 * mm  # above the board

    def build(self):
        self.pcb = Pcb()
        width = self.pcb.width + self.usb_gap + self.end_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (self.side_gap + self.wall)
        levels = Stack(floor=self.wall, standoff=self.standoff, board=self.pcb.thickness, headroom=self.headroom)
        self.case = Case(width=width, depth=depth, height=levels.height, wall=self.wall,
                         standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         board_x=self.wall + self.usb_gap + self.pcb.width / 2 - width / 2,  # by its socket end
                         socket_at=levels.top("board") + USB_C.socket_h / 2)  # the socket's centre
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # a rectangle fits at 0 or 180deg: say which
        joint(self.case.rim, self.lid.seat)

    def checks(self):
        yield gap(self.pcb.plug, self.case.outside, at_most=1.5 * mm)  # the plug seats: the socket reaches the outside
        yield fits(self.pcb, inside=self.case, margin=0.3 * mm)  # the socket stands in its opening
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)


__main_part__ = Enclosure
```

### A printed holder

A desk tool holder that screws to a wall through its back: one pocket cut
down from the top stops 2mm above the bed, so the floor is solid; two
countersunk holes, each `hole.clearance(M4_FLAT, seat="countersink")`, go
through the back wall from inside; the bed edges are chamfered.

```toml project.toml
[project]
process = "fdm"
material = "petg"

[fdm]
min_wall = "1.2mm"

[fits]
hole = "0.2mm"
```

```python
"""A desk tool holder, screwed to a wall through its back: printed open side
up, one pocket cut down from the top that stops 2mm above the bed, so the
floor is solid; two countersunk screw holes through the back wall."""
from aicad import M4_FLAT, Chamfer, Extrude, Holes, Length, Part, Sketch, check, hole, min_wall, mm


class Holder(Part):
    width: Length = 80 * mm
    depth: Length = 50 * mm
    height: Length = 90 * mm
    wall: Length = 4 * mm  # a countersunk M4 takes 2.43mm of it; the under seat check wants 1.2mm left
    floor: Length = 2 * mm

    def build(self):
        self.body = Extrude(Sketch.rect(self.width, self.depth), self.height)
        inside = Sketch.rect(self.width - 2 * self.wall, self.depth - 2 * self.wall)
        self.pocket = Extrude(inside.on(self.body.end), self.height - self.floor, cut=True)
        back = self.pocket.side["+v"]  # the back wall's inner face
        self.screws = Holes(hole.clearance(M4_FLAT, seat="countersink"),
                            at=[(-20 * mm, 25 * mm), (20 * mm, 25 * mm)]).through(back)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.start)  # against the first layer's flare

    def checks(self):
        yield min_wall()
        yield check("solid floor", self.floor >= 2 * mm)


__main_part__ = Holder
```

## Checks

- `min_wall()`: every wall at least the project's `[fdm] min_wall`
  (heuristic: opposite flat faces, as the `thin-wall` lint).
- `fits(self.pcb, inside=self.case, margin=0.3*mm)`: the board lies inside
  the case, 0.3mm clear of every face (its socket stands in the opening);
  the standoff tops it is jointed to are left out.
- `no_interference(self.lid, self.case)` and `no_interference(self.lid,
  self.pcb)`: the lid's lip clears the wall and the board's components.
- `gap(self.pcb.plug, self.case.outside, at_most=1.5*mm)`: the socket
  reaches the outside (measured to the opening's edge, so a little over 1mm).
- Spec holes check themselves (`inserts: insert wall`, `under seat`).
- `check()` for what aicad does not measure, with the rule in its name:
  `check("the insert holes stay blind over a wall-thick floor", ...)`,
  `check("solid floor", floor >= 2*mm)`.
- `aicad measure parts/holder.py "distance(holder.pocket.end,
  holder.body.start)"` is the floor's thickness.
- Render the case alone (`aicad render parts/enclosure.py --part case`),
  and sections through the standoffs (`--section yz:26`) and the socket
  (`xz:0`) to see the board on them, the lip inside the wall, the plug's reach.
