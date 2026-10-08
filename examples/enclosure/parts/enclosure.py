"""An example project: a printed case for the board in pcb.py. The board sits
on four standoffs, fastened with M3 screws into heat-set inserts; a lid with
a locating lip closes the top. The board's USB-C socket is at its left end:
the board is placed by that end, 0.5mm from the inner wall, and the wall is
thinned from inside to a 1.2mm web in front of the socket, so the socket's
mouth is 1.2mm from the outside and a plug seats: within about 1mm (USB_C's
`max_recess`), at the thinnest wall the printer makes (`min_wall`). A
`gap()` between the socket's mouth and the case's outer face checks it, and
`aicad measure parts/enclosure.py "distance(enclosure.pcb.usb,
enclosure.case.body.left)"` measures it.

The lid is screwed down with four countersunk M3 screws (`M3_FLAT`, ISO
10642) into heat-set inserts in corner bosses that rise to the rim:
`hole.clearance(M3_FLAT, seat="countersink")` cuts each seat at the head's
own 90deg cone, 0.2mm below flush, and `hole.insert(M3_HEATSET)` each
insert's hole, printed 0.2mm over; each brings its check (the insert's wall,
the material under the seat), and `screw_fits` proves an M3x8 engages the
inserts without bottoming out. A knob sits on the board's pot:
`hole.bore(D_SHAFT_6, fit="press")` makes its printed D-bore 0.1mm over the
shaft, never under it, so `no_interference(knob, pcb)` holds; a `Tool` on
the shaft cuts the lid's room for it. Print files, each piece on its bed
face: `aicad export parts/enclosure.py --format stl --each` (`out/print/`).

The opening is cut by the plug: a `Plug` (a `Tool`, the clearance envelope
of a USB-C plug) is jointed to the board's `usb` port and cut from the case
(`Cut(self.case, by=self.plug)`), so the opening is the plug's size plus its
clearance, wherever the board goes. Its 45deg roof (`point`) prints without
support. The `opening-too-small` lint checks that the plug can come out.

Each part is modelled in the pose it prints in, and the assembly joints
them together: the board by its hole pattern, the lid by its seat on the
rim, the knob by its bore's mouth on the shaft's tip. It follows the
housing-electronics skill (`aicad skill housing-electronics`) and the
fitting-parts skill's hole vocabulary (`aicad help holes`); it was the
fdm-enclosures guide's, now deprecated.

Its heights are one `Stack` (floor, standoff, board, headroom), and the
socket's recess is placed at a point of the case (`xyz`), not converted to
the wall's (u, v).

    uv run aicad build parts/enclosure.py --root examples/enclosure"""
from aicad import (
    D_SHAFT_6, M3_FLAT, M3_HEATSET, USB_C, Assembly, Bolt, Box, Cut, Cylinder, Datum, Extrude, Holes, Insert, Length,
    Part, Shell, Sketch, Stack, Tool, check, deg, gap, hole, joint, min_wall, mm, no_interference, screw_fits, xyz,
)
from aicad.kits.electronics import Plug
from parts.pcb import Pcb, corners


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top,
    which prints without support in an upright wall (a flat top is a bridge)."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


def boss_inset(wall, boss_d):
    """How far a corner boss's centre sits in from the outside: 1.5mm into both walls, so no crevice is left."""
    return wall + boss_d / 2 - 1.5 * mm


class Case(Part):
    """An open box, floor on the bed, with the standoffs on its floor and a boss in each corner for the lid."""

    width: Length = 60 * mm
    depth: Length = 40 * mm
    height: Length = 25 * mm
    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of the socket: three perimeters
    standoff: Length = 6 * mm  # the board's height above the floor
    boss_d: Length = 8 * mm  # 1.9mm round each insert's printed 4.2mm hole: the insert's 1.6mm and more
    hole_dx: Length = 43 * mm
    hole_dy: Length = 23 * mm
    board_x: Length = 0 * mm  # the board's centre along x
    socket_at: Length = 11 * mm  # the socket's middle above the bed
    insert: Insert = M3_HEATSET

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy, self.board_x))
        self.inserts = Holes(hole.insert(self.insert)).through(self.standoffs.top)  # blind, 1mm deeper, wall checked
        inset = boss_inset(self.wall, self.boss_d)
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(
            corners(self.width - 2 * inset, self.depth - 2 * inset))  # up to the rim
        self.lid_inserts = Holes(hole.insert(self.insert)).through(self.bosses.top)
        # the left wall thinned from inside, round the socket, so its mouth comes within 1.2mm of the outside;
        # pointed, like the opening the plug cuts through what is left
        at = xyz(y=0 * mm, z=self.socket_at)  # on the inner left face, in the case's axes
        self.recess = Extrude(pointed(12 * mm, 6 * mm).on(self.cavity.inner(self.body.left), offset=at),
                              self.wall - self.web, cut=True)
        self.port("board", self.inserts, hardware=self.insert)  # frame at the pattern centre, n +z
        self.port("rim", self.cavity.rim)
        self.port("outside", self.body.left)  # the outer face the socket's mouth is measured to

    def checks(self):
        yield min_wall()


class Lid(Part):
    """A plate with a lip that drops into the opening, its corners cut back round the case's bosses, screwed into
    them with countersunk M3 screws; printed plate down, so each countersink opens onto the bed (a 45deg cone)."""

    width: Length = 60 * mm
    depth: Length = 40 * mm
    thickness: Length = 3.2 * mm  # 1.34mm left under each countersink: the project's 1.2mm min_wall and more
    wall: Length = 2 * mm  # the case wall the lip sits inside
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_height: Length = 3 * mm
    boss_d: Length = 8 * mm  # the case's corner bosses
    screw: Bolt = M3_FLAT

    def build(self):
        inset = 2 * (self.wall + self.gap)
        boss_at = boss_inset(self.wall, self.boss_d)
        at = corners(self.width - 2 * boss_at, self.depth - 2 * boss_at)  # on the case's bosses
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(self.width - inset, self.depth - inset, self.lip_height).on(self.plate.top)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_height, cut=True)  # the lip clears the bosses
        self.screws = Holes(hole.clearance(self.screw, seat="countersink"), at=at).through(self.plate.bottom)
        # the notches split plate.top, and a port names one face: the lid seats on a datum at its level
        self.top_plane = Datum.offset(self.origin, self.thickness)
        self.port("seat", self.top_plane)


class Knob(Part):
    """A knob for the pot's D-shaft, printed on its top face, bore up: its D-bore is hole.bore(D_SHAFT_6,
    fit="press"), 6.1mm with a 4.6mm flat on FDM (aicad help holes), blind, so the top is whole; opening up, the
    bore's end is a floor, not a roof to bridge."""

    radius: Length = 10 * mm
    height: Length = 15 * mm
    bore_depth: Length = 10 * mm

    def build(self):
        self.body = Cylinder(self.radius, self.height)
        self.bore = Holes(hole.bore(D_SHAFT_6, fit="press"), self.bore_depth).through(self.body.top)
        self.port("mouth", self.body.top)  # the bore's mouth, on its axis: the knob turns over onto the shaft

    def checks(self):
        yield min_wall()


class ShaftRoom(Tool):
    """The room the pot's shaft needs through the lid: a cylinder `clear` round the D_SHAFT_6, on its axis, from
    the pot's top to the shaft's tip."""

    clear: Length = 0.5 * mm  # round the shaft, each side: it turns free of the lid (typical)
    length: Length = 20 * mm  # the shaft's length above the pot

    def build(self):
        self.body = Cylinder(D_SHAFT_6.d / 2 + self.clear, self.length)
        self.port("base", self.body.bottom)


class Enclosure(Assembly):
    """Everything is sized from the board: change Pcb and the case follows."""

    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of the socket: three perimeters, the project's min_wall
    usb_gap: Length = 0.5 * mm  # the board's socket end to the inner wall
    end_gap: Length = 3 * mm  # its other end to the inner wall
    side_gap: Length = 8 * mm  # its long edges to the inner wall: room for the corner bosses
    standoff: Length = 6 * mm
    headroom: Length = 15 * mm  # above the board, for its components and the pot
    engage: Length = 7.5 * mm  # how far the shaft goes into the knob's 10mm bore

    def build(self):
        self.pcb = Pcb(overhang=self.usb_gap + self.wall - self.web)  # the socket reaches the web
        width = self.pcb.width + self.usb_gap + self.end_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (self.side_gap + self.wall)
        levels = Stack(floor=self.wall, standoff=self.standoff, board=self.pcb.thickness, headroom=self.headroom)
        self.case = Case(
            width=width, depth=depth, height=levels.height, wall=self.wall, web=self.web,
            standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
            board_x=self.wall + self.usb_gap + self.pcb.width / 2 - width / 2,  # placed by its socket end
            socket_at=levels.top("board") + self.pcb.socket_h / 2,
        )
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # 43 x 23mm fits at 0 or 180deg: say which
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm  # round the plug's tip and overmold, each side
        # a full 45deg point on the tip: half its width with the clearance, so the opening has no flat roof
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)  # the opening: the plug's envelope, through the 1.2mm web
        self.knob = Knob()
        joint(self.pcb.shaft_tip, self.knob.mouth, offset=(0 * mm, 0 * mm, -self.engage))
        self.shaft_room = ShaftRoom(length=self.pcb.shaft_l)
        joint(self.pcb.shaft_tip, self.shaft_room.base, offset=(0 * mm, 0 * mm, -self.pcb.shaft_l))  # on the pot
        self.shaft_hole = Cut(self.lid, by=self.shaft_room)  # the lid's room round the shaft

    def checks(self):
        yield no_interference(self.pcb, self.case)  # the socket stands in the recess, clear of the wall
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield no_interference(self.knob, self.pcb)  # the printed press bore is never smaller than the shaft
        yield no_interference(self.knob, self.lid)
        yield screw_fits(M3_FLAT, 8 * mm, through=self.lid.screws, into=self.case.lid_inserts)
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.usb_gap, self.end_gap, self.side_gap) >= 0.5 * mm)
        yield gap(self.pcb.socket_face, self.case.outside, at_most=max(USB_C.max_recess, self.web),
                  name="the socket's mouth within about 1mm of the outside (USB_C.max_recess, typical) or at a "
                       "min_wall web")


__main_part__ = Enclosure
