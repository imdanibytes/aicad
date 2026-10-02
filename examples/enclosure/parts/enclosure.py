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

The opening is cut by the plug: a `Plug` (a `Tool`, the clearance envelope
of a USB-C plug) is jointed to the board's `usb` port and cut from the case
(`Cut(self.case, by=self.plug)`), so the opening is the plug's size plus its
clearance, wherever the board goes. Its 45deg roof (`point`) prints without
support. The `opening-too-small` lint checks that the plug can come out.

Each part is modelled in the pose it prints in, and the assembly joints
them together: the board by its hole pattern, the lid by its seat on the
rim. It follows the housing-electronics skill (`aicad skill
housing-electronics`); it was the fdm-enclosures guide's, now deprecated.
Its lid only drops in on its lip: a lid that must stay shut takes screws
into inserts in corner bosses, as the skill's example does.

    uv run aicad build parts/enclosure.py --root examples/enclosure"""
from aicad import (
    M3_HEATSET, USB_C, Assembly, Box, Cut, Cylinder, Extrude, Holes, Insert, Length, Part, Shell, Sketch, check, deg,
    gap, insert_hole, joint, min_wall, mm, no_interference,
)
from aicad.kits.electronics import Plug
from parts.pcb import Pcb, corners


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top,
    which prints without support in an upright wall (a flat top is a bridge)."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


class Case(Part):
    """An open box, floor on the bed, with the standoffs on its floor."""

    width: Length = 60 * mm
    depth: Length = 40 * mm
    height: Length = 25 * mm
    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of the socket: three perimeters
    standoff: Length = 6 * mm  # the board's height above the floor
    boss_d: Length = 7 * mm  # standoff diameter: 1.5mm of wall around the insert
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
        self.inserts = Holes(*insert_hole(self.insert)).through(self.standoffs.top)  # one in each standoff
        # the left wall thinned from inside, round the socket, so its mouth comes within 1.2mm of the outside;
        # pointed, like the opening the plug cuts through what is left. Inside the left wall: n +x, u +y, v +z.
        at = (0 * mm, self.socket_at - (self.wall + self.height) / 2)  # from the inner face's centre
        self.recess = Extrude(pointed(12 * mm, 6 * mm).on(self.cavity.inner(self.body.left), offset=at),
                              self.wall - self.web, cut=True)
        self.port("board", self.inserts, hardware=self.insert)  # frame at the pattern centre, n +z
        self.port("rim", self.cavity.rim)
        self.port("outside", self.body.left)  # the outer face the socket's mouth is measured to

    def checks(self):
        yield min_wall()


class Lid(Part):
    """A plate with a lip that drops into the opening; printed plate down."""

    width: Length = 60 * mm
    depth: Length = 40 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm  # the case wall the lip sits inside
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_height: Length = 3 * mm

    def build(self):
        inset = 2 * (self.wall + self.gap)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(self.width - inset, self.depth - inset, self.lip_height).on(self.plate.top)
        self.port("seat", self.plate.top)  # the face that rests on the case rim


class Enclosure(Assembly):
    """Everything is sized from the board: change Pcb and the case follows."""

    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of the socket: three perimeters, the project's min_wall
    usb_gap: Length = 0.5 * mm  # the board's socket end to the inner wall
    gap: Length = 3 * mm  # every other board edge to the inner wall
    standoff: Length = 6 * mm
    headroom: Length = 15 * mm  # above the board, for its components

    def build(self):
        self.pcb = Pcb(overhang=self.usb_gap + self.wall - self.web)  # the socket reaches the web
        width = self.pcb.width + self.usb_gap + self.gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (self.gap + self.wall)
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(
            width=width, depth=depth, height=board_top + self.headroom, wall=self.wall, web=self.web,
            standoff=self.standoff,
            hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
            board_x=self.wall + self.usb_gap + self.pcb.width / 2 - width / 2,  # placed by its socket end
            socket_at=board_top + self.pcb.socket_h / 2,
        )
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # 43 x 23mm fits at 0 or 180deg: say which
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm  # round the plug's tip and overmold, each side
        # a full 45deg point on the tip: half its width with the clearance, so the opening has no flat roof
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)  # the opening: the plug's envelope, through the 1.2mm web

    def checks(self):
        yield no_interference(self.pcb, self.case)  # the socket stands in the recess, clear of the wall
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    self.usb_gap >= 0.5 * mm and self.gap >= 0.5 * mm)
        yield gap(self.pcb.socket_face, self.case.outside, at_most=max(USB_C.max_recess, self.web),
                  name="the socket's mouth within about 1mm of the outside (USB_C.max_recess, typical) or at a "
                       "min_wall web")


__main_part__ = Enclosure
