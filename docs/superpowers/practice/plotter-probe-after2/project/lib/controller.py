"""The plotter's controller board under a printed cover: a 60 x 55mm board (assumed: a generic stepper-driver
controller, holes 3.5mm in from each corner; the brief gives only the outline), a printed case that screws to the
base and a cover with a locating lip, after aicad's housing-electronics skill and examples/enclosure.

Intake: holds a 60 x 55 x 1.6mm board with its parts (a 12mm envelope, assumed) and a USB-C socket on one end
(assumed: the host link); the motor and servo leads leave through a slot in the opposite wall; PETG, no heat to
speak of. Options: a tub and a flat lid (chosen: it prints with no support and the board drops in) or a clamshell
split along the board's plane (the board then cannot be got at without undoing the lid); screws in corner bosses
into M3 inserts (chosen: the cover comes off often while wiring) or snaps (a snap beam is one more thing to break).
Printing: the case on its floor (open side up), the cover on its plate (lip up)."""
from aicad import (M3, M3_FLAT, M3_HEATSET, USB_C, Assembly, Box, Cut, Cylinder, Datum, Extrude, Holes, Insert, Length,
                   Part, Pose, Shell, Sketch, Stack, check, deg, gap, hole, joint, min_wall, mm, no_interference, screw_fits,
                   xyz)
from aicad.catalog import Bolt
from aicad.kits.electronics import Plug

BOARD_W, BOARD_D = 60 * mm, 55 * mm  # the brief's controller board (outline given; thickness and holes assumed)
HOLE_DX, HOLE_DY = 53 * mm, 48 * mm  # holes 3.5mm in from each corner (assumed)
PARTS_H = 12 * mm  # the board's components envelope above it (assumed)
WALL = 2 * mm
BOSS_D = 8 * mm


def corners(dx, dy, x=0 * mm):
    """Four (u, v) offsets on a dx by dy rectangle, centred on (x, 0)."""
    return [(x + u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top (no flat roof to bridge)."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


def boss_inset(wall, boss_d):
    return wall + boss_d / 2 - 1.5 * mm


class Pcb(Part):
    """The controller board: bought in (process none, FR4), a USB-C socket at its left end and a components
    envelope on top (assumed sizes)."""

    process = "none"
    material = "fr4"
    width: Length = BOARD_W
    depth: Length = BOARD_D
    thickness: Length = 1.6 * mm
    overhang: Length = 1.3 * mm  # the socket's mouth past the board's left edge
    socket_w: Length = USB_C.socket_w
    socket_h: Length = USB_C.socket_h
    socket_l: Length = 7.4 * mm

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.mounting = Holes(hole.clearance(M3, "close"), at=corners(HOLE_DX, HOLE_DY)).through(self.board.top)
        self.socket = Box(self.socket_l, self.socket_w, self.socket_h).on(
            self.board.top, offset=(self.socket_l / 2 - self.width / 2 - self.overhang, 0 * mm))
        self.parts = Box(self.width - 18 * mm, self.depth - 14 * mm, PARTS_H).on(
            self.board.top, offset=(4 * mm, 0 * mm))
        self.port("mount", self.mounting, face=self.board.bottom, hardware=M3)
        self.port("underside", self.board.bottom, load="up")
        self.mouth = Datum.frame(at=(-self.width / 2 - self.overhang, 0 * mm, self.thickness + self.socket_h / 2),
                                 normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("socket_face", self.socket.left)


class Case(Part):
    """An open box, floor on the bed, four standoffs on the board's holes, a boss in each corner for the cover, two
    ears with an M3 bolt each through the base (nut and washer under it), a slot for the leads in the right wall."""

    width: Length = 70 * mm
    depth: Length = 75 * mm
    height: Length = 25 * mm
    wall: Length = WALL
    web: Length = 1.2 * mm
    standoff: Length = 6 * mm
    board_x: Length = 0 * mm
    socket_at: Length = 11 * mm
    insert: Insert = M3_HEATSET

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(BOSS_D / 2, self.standoff).on(floor).at_each(corners(HOLE_DX, HOLE_DY, self.board_x))
        self.inserts = Holes(hole.insert(self.insert)).through(self.standoffs.top)
        inset = boss_inset(self.wall, BOSS_D)
        self.bosses = Cylinder(BOSS_D / 2, self.height - self.wall).on(floor).at_each(
            corners(self.width - 2 * inset, self.depth - 2 * inset))
        self.lid_inserts = Holes(hole.insert(self.insert)).through(self.bosses.top)
        self.recess = Extrude(pointed(12 * mm, 6 * mm).on(self.cavity.inner(self.body.left),
                                                          offset=xyz(y=0 * mm, z=self.socket_at)),
                              self.wall - self.web, cut=True)
        self.leads_a = Extrude(pointed(16 * mm, 6 * mm).on(self.cavity.inner(self.body.right),
                                                           offset=xyz(y=-17 * mm, z=8 * mm)), self.wall, cut=True)
        self.leads_b = Extrude(pointed(16 * mm, 6 * mm).on(self.cavity.inner(self.body.right),
                                                           offset=xyz(y=17 * mm, z=8 * mm)), self.wall, cut=True)
        ears = [self.depth / 2 + 4 * mm, -(self.depth / 2 + 4 * mm)]
        self.ears = Box(24 * mm, 14 * mm, 6 * mm).at_each([Pose(0 * mm, y, 0 * mm) for y in ears])
        self.base_screws = Holes(hole.clearance(M3, seat="counterbore")).through(self.ears.top)
        self.port("board", self.inserts, hardware=self.insert)
        self.port("rim", self.cavity.rim)
        self.port("outside", self.body.left)

    def checks(self):
        yield min_wall()


class Lid(Part):
    """A plate with a lip that drops into the opening, its corners cut back round the bosses, four countersunk M3
    screws; printed plate down."""

    width: Length = 70 * mm
    depth: Length = 75 * mm
    thickness: Length = 3.2 * mm
    wall: Length = WALL
    gap: Length = 0.3 * mm
    lip_height: Length = 3 * mm
    screw: Bolt = M3_FLAT

    def build(self):
        inset = 2 * (self.wall + self.gap)
        boss_at = boss_inset(self.wall, BOSS_D)
        at = corners(self.width - 2 * boss_at, self.depth - 2 * boss_at)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(self.width - inset, self.depth - inset, self.lip_height).on(self.plate.top)
        self.notches = Extrude(Sketch.circle(BOSS_D / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_height, cut=True)
        self.screws = Holes(hole.clearance(self.screw, seat="countersink"), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)
        self.port("seat", self.top_plane)
        self.port("lip_outer", self.lip.left)  # the lip's -x face: measured against the case's inner wall


class Controller:
    """The controller built into `root`: root.<name>_pcb, _case, _lid, _plug, _usb (the opening)."""

    web = 1.2 * mm  # the wall left in front of the socket: three perimeters
    usb_gap = 0.5 * mm  # the socket end to the inner wall
    end_gap = 3 * mm
    side_gap = 8 * mm
    standoff = 6 * mm
    headroom = 14 * mm

    def __init__(self, root, name, x, y):
        self.root, self.name = root, name
        self.build(x, y)

    def put(self, key, node):
        setattr(self.root, f"{self.name}_{key}", node)
        setattr(self, key, node)
        return node

    def build(self, x, y):
        pcb = self.put("pcb", Pcb(overhang=self.usb_gap + WALL - self.web))
        width = pcb.width + self.usb_gap + self.end_gap + 2 * WALL
        depth = pcb.depth + 2 * (self.side_gap + WALL)
        self.levels = Stack(floor=WALL, standoff=self.standoff, board=pcb.thickness + PARTS_H, headroom=self.headroom - PARTS_H + 2 * mm)
        case = self.put("case", Case(width=width, depth=depth, height=self.levels.height, standoff=self.standoff,
                                     board_x=WALL + self.usb_gap + pcb.width / 2 - width / 2,
                                     socket_at=self.levels.bottom("board") + pcb.thickness + pcb.socket_h / 2).at(x, y, 0 * mm))
        self.put("lid", Lid(width=width, depth=depth))
        joint(case.board, pcb.mount, turn=0 * deg)
        joint(case.rim, self.lid.seat)
        clear = 0.3 * mm
        self.put("plug", Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear))
        joint(pcb.usb, self.plug.tip)
        self.put("usb", Cut(case, by=self.plug))

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield screw_fits(M3_FLAT, 8 * mm, through=self.lid.screws, into=self.case.lid_inserts)
        yield screw_fits(M3, 8 * mm, through=self.pcb.mounting, into=self.case.inserts)
        yield gap(self.pcb.socket_face, self.case.outside, at_most=self.web,
                  name="the socket's mouth at a min_wall web from the outside")
